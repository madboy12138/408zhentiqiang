from __future__ import annotations

import asyncio
import json
import time
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.inline.events import (
    _emit_card_part_event,
    _emit_card_patch_event,
    _emit_tool_call_event,
    _emit_tool_result_event,
)
from app.services.inline.prompts import _json_compact
from app.services.tools import ToolContext, ToolContextState, ToolError, execute_tool, lookup


def _parse_tool_arguments(raw_arguments: str) -> tuple[dict, str | None]:
    raw = str(raw_arguments or "").strip()
    if not raw:
        return {}, None
    if len(raw) > int(settings.tool_arguments_max_chars):
        return {}, "arguments_too_large"
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}, "invalid_arguments_json"
    if not isinstance(value, dict):
        return {}, "invalid_arguments"
    return {key: value for key, value in value.items() if key != "user_id"}, None


def _truncate_tool_result(result: dict) -> dict:
    limit = int(settings.tool_result_max_chars)
    encoded = _json_compact(result)
    if limit <= 0 or len(encoded) <= limit:
        return result
    return {"truncated": True, "raw_json_prefix": encoded[:limit]}


def _tool_call_for_prompt(*, tool_call_id: str, name: str, arguments: dict) -> dict:
    return {
        "id": tool_call_id,
        "type": "function",
        "function": {
            "name": name,
            "arguments": _json_compact(arguments),
        },
    }


def _apply_tool_statement_timeout(db: Session, *, enabled: bool) -> None:
    if not enabled:
        return
    bind = db.get_bind()
    if bind.dialect.name == "sqlite":
        return
    timeout_ms = max(int(settings.tool_db_statement_timeout_ms), 1)
    db.execute(text("SELECT set_config('statement_timeout', :ms, true)").bindparams(ms=str(timeout_ms)))


def _run_tool_executor(
    *,
    name: str,
    caller_user_id: int,
    arguments: dict,
    emit_card_part=None,
    emit_card_patch=None,
    tool_context: ToolContext | None = None,
) -> dict:
    with SessionLocal() as db:
        spec = lookup(name)
        _apply_tool_statement_timeout(db, enabled=bool(spec and spec.is_side_effect))
        try:
            result = execute_tool(
                db,
                name=name,
                caller_user_id=caller_user_id,
                arguments=arguments,
                emit_card_part=emit_card_part,
                emit_card_patch=emit_card_patch,
                tool_context=tool_context,
            )
            db.commit()
            return result
        except Exception:
            db.rollback()
            raise


async def _execute_tool_call(
    *,
    thread_id,
    assistant_message_id,
    user_message_id,
    caller_user_id: int,
    round_num: int,
    raw_tool_call: dict,
    raw_user_text: str,
    tool_context_state: ToolContextState,
) -> tuple[dict, dict]:
    tool_call_id = str(raw_tool_call.get("id") or f"call_{uuid4().hex}")
    name = str(raw_tool_call.get("name") or "").strip()
    raw_arguments = str(raw_tool_call.get("arguments") or "")
    arguments, parse_error = _parse_tool_arguments(raw_arguments)
    spec = lookup(name) if name else None
    _emit_tool_call_event(
        thread_id=thread_id,
        assistant_message_id=assistant_message_id,
        tool_call_id=tool_call_id,
        name=name,
        arguments=arguments,
        round_num=round_num,
    )

    started_at = time.perf_counter()
    result = None
    error = None
    tool_context = None
    if not name or spec is None:
        error = {"code": "unknown_tool", "message": "未知工具"}
    elif parse_error == "arguments_too_large":
        error = {"code": "arguments_too_large", "message": "工具参数过长"}
    elif parse_error == "invalid_arguments_json":
        error = {"code": "invalid_arguments_json", "message": "工具参数不是合法 JSON"}
    elif parse_error is not None:
        error = {"code": "invalid_arguments", "message": "工具参数不是合法 JSON object"}
    else:
        tool_context = ToolContext(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            user_message_id=user_message_id,
            user_id=caller_user_id,
            round_num=round_num,
            raw_user_text=raw_user_text,
            state=tool_context_state,
        )

        def emit_card_part(card: dict) -> None:
            _emit_card_part_event(
                thread_id=thread_id,
                assistant_message_id=assistant_message_id,
                card=card,
            )

        def emit_card_patch(card_id: str, patch: dict) -> bool:
            return _emit_card_patch_event(
                assistant_message_id=assistant_message_id,
                card_id=card_id,
                patch=patch,
            )

        try:
            timeout_seconds = float(spec.timeout_seconds or settings.tool_execution_timeout_seconds)
            result = await asyncio.wait_for(
                asyncio.to_thread(
                    _run_tool_executor,
                    name=name,
                    caller_user_id=caller_user_id,
                    arguments=arguments,
                    emit_card_part=emit_card_part,
                    emit_card_patch=emit_card_patch,
                    tool_context=tool_context,
                ),
                timeout=timeout_seconds,
            )
            result = _truncate_tool_result(result if isinstance(result, dict) else {"value": result})
            if name == "classify_ad_hoc_intent" and isinstance(result, dict):
                tool_context_state.last_intent_type = str(result.get("intent_type") or "")
                try:
                    tool_context_state.last_intent_confidence = float(result.get("confidence"))
                except (TypeError, ValueError):
                    tool_context_state.last_intent_confidence = None
                raw_point_ids = result.get("point_ids") if isinstance(result.get("point_ids"), list) else []
                tool_context_state.last_intent_point_ids = [str(item) for item in raw_point_ids]
                tool_context_state.last_out_of_scope = bool(result.get("out_of_scope"))
        except asyncio.TimeoutError:
            error = {"code": "tool_timeout", "message": "工具执行超时"}
        except ValidationError as exc:
            first = exc.errors()[0] if exc.errors() else {}
            error = {"code": "invalid_arguments", "message": str(first.get("msg") or "参数校验失败")}
        except ToolError as exc:
            error = {"code": exc.code, "message": exc.message}
        except Exception as exc:
            error = {"code": "tool_failed", "message": str(exc) or "工具执行失败"}

    duration_ms = int((time.perf_counter() - started_at) * 1000)
    _emit_tool_result_event(
        thread_id=thread_id,
        assistant_message_id=assistant_message_id,
        tool_call_id=tool_call_id,
        result=result,
        error=error,
        duration_ms=duration_ms,
    )
    summary = {
        "round": int(round_num),
        "tool_call_id": tool_call_id,
        "name": name,
        "duration_ms": duration_ms,
        "status": "error" if error else "ok",
        "side_effects": tool_context.consume_side_effects() if tool_context is not None else [],
    }
    if error:
        summary["error_code"] = error["code"]
    tool_result = {
        "tool_call_id": tool_call_id,
        "name": name,
        "arguments": arguments,
        "result": result,
        "error": error,
        "duration_ms": duration_ms,
    }
    return tool_result, summary
