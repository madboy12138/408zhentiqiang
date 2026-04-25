from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import api_error
from app.core.time import now_utc
from app.db.session import SessionLocal
from app.models import LearningActivity, Message, Thread, ThreadEvent
from app.services import deepseek
from app.services import turn_cancellation
from app.services.home_context_service import build_home_context_snapshot
from app.services.inline.context import _get_system_snapshot
from app.services.inline.events import (
    _append_event,
    _append_event_to_thread,
    _flush_text_delta,
)
from app.services.inline.prompts import (
    CONCEPT_EXPLAIN_PROMPT_VERSION,
    HOME_ORCHESTRATOR_PROMPT_VERSION,
    _json_compact,
    _message_text,
    build_orchestrated_prompt_messages,
    build_prompt_messages,
)
from app.services.inline.tool_runner import (
    _execute_tool_call,
    _tool_call_for_prompt,
)
from app.services.tools import ToolContextState, to_deepseek_tools


logger = logging.getLogger(__name__)

FORCED_INLINE_ERROR_PARTIAL_TEXT = "这是已生成的部分回答。"
BACKGROUND_FAILURE_TEXT = "回复生成失败，请稍后重试。"
BACKGROUND_FAILURE_ERROR = {"code": "background_task_failed", "message": BACKGROUND_FAILURE_TEXT}

ASK_AGENT_ACTION = {
    "action_id": "ask_agent",
    "label": "问 Agent",
    "kind": "secondary",
    "handler": "server",
}

FOLLOWUP_ACTIONS = {
    "home": [
        {"action_id": "copy_answer", "label": "复制回答", "enabled": True, "handler": "client"},
        {"action_id": "close_inline", "label": "返回首页", "enabled": True, "handler": "client"},
    ],
    "practice": [
        {"action_id": "view_analysis", "label": "看详细解析", "enabled": False, "reason": "即将上线"},
        {"action_id": "similar_practice", "label": "就这个知识点刷 3 题", "enabled": False, "reason": "即将上线"},
        {"action_id": "add_to_wrong_book", "label": "加入错题本", "enabled": False, "reason": "即将上线"},
        {"action_id": "copy_answer", "label": "复制回答", "enabled": True, "handler": "client"},
        {"action_id": "close_inline", "label": "返回题目", "enabled": True, "handler": "client"},
    ],
    "review": [
        {"action_id": "retry_question", "label": "再试一次", "enabled": False, "reason": "即将上线"},
        {"action_id": "mark_mastered", "label": "标记已掌握", "enabled": False, "reason": "即将上线"},
        {"action_id": "view_analysis", "label": "看详细解析", "enabled": False, "reason": "即将上线"},
        {"action_id": "copy_answer", "label": "复制回答", "enabled": True, "handler": "client"},
        {"action_id": "close_inline", "label": "返回题目", "enabled": True, "handler": "client"},
    ],
}


@dataclass(frozen=True)
class InlinePostResult:
    message_id: str
    thread_id: str


class _TextAccumulator:
    def __init__(self, *, min_chars: int, interval_ms: int) -> None:
        self.min_chars = max(int(min_chars or 1), 1)
        self.interval_seconds = max(float(interval_ms or 0) / 1000, 0)
        self.buffer: list[str] = []
        self.full_text_parts: list[str] = []
        self.last_flush_at = time.perf_counter()

    def feed(self, text_delta: str) -> str:
        text = str(text_delta or "")
        if not text:
            return ""
        self.buffer.append(text)
        self.full_text_parts.append(text)
        elapsed = time.perf_counter() - self.last_flush_at
        if sum(len(item) for item in self.buffer) >= self.min_chars or elapsed >= self.interval_seconds:
            return self.drain()
        return ""

    def drain(self) -> str:
        if not self.buffer:
            return ""
        text = "".join(self.buffer)
        self.buffer = []
        self.last_flush_at = time.perf_counter()
        return text

    def total_text(self) -> str:
        return "".join(self.full_text_parts)


def _latest_turn_start_event(db: Session, *, thread_id) -> ThreadEvent | None:
    start_events = db.scalars(
        select(ThreadEvent)
        .where(
            and_(
                ThreadEvent.thread_id == thread_id,
                ThreadEvent.event_name == "message.start",
            )
        )
        .order_by(ThreadEvent.seq.desc())
        .limit(20)
    ).all()
    return next(
        (
            event
            for event in start_events
            if isinstance(event.payload, dict)
            and event.payload.get("role") in {"user", "assistant"}
        ),
        None,
    )


def _has_message_end(db: Session, *, thread_id, message_id) -> bool:
    return (
        db.scalar(
            select(ThreadEvent.id)
            .where(
                and_(
                    ThreadEvent.thread_id == thread_id,
                    ThreadEvent.message_id == message_id,
                    ThreadEvent.event_name == "message.end",
                )
            )
            .limit(1)
        )
        is not None
    )


def _content_with_background_error(content: list | None) -> list[dict]:
    existing = content if isinstance(content, list) else []
    cards = [
        part
        for part in existing
        if isinstance(part, dict) and part.get("type") == "card"
    ]
    text_parts = [
        str(part.get("text") or "").strip()
        for part in existing
        if isinstance(part, dict) and part.get("type") == "text"
    ]
    current_text = "\n".join(part for part in text_parts if part).strip()
    text = f"{current_text}\n\n{BACKGROUND_FAILURE_TEXT}" if current_text else BACKGROUND_FAILURE_TEXT
    return [{"type": "text", "text": text}, *cards]


def _finalize_open_assistant_failure(db: Session, *, thread: Thread, start_event: ThreadEvent) -> bool:
    if start_event.message_id is None or _has_message_end(db, thread_id=thread.id, message_id=start_event.message_id):
        return False
    message = db.scalar(select(Message).where(Message.id == start_event.message_id).with_for_update())
    if message is None:
        return False

    message.content = _content_with_background_error(message.content)
    meta = message.meta if isinstance(message.meta, dict) else {}
    message.meta = {**meta, "error": BACKGROUND_FAILURE_ERROR}
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message.id,
        event_name="content.delta",
        payload={
            "message_id": str(message.id),
            "index": 0,
            "type": "text",
            "text_delta": BACKGROUND_FAILURE_TEXT,
        },
    )
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message.id,
        event_name="error",
        payload={"message_id": str(message.id), **BACKGROUND_FAILURE_ERROR, "retriable": True},
    )
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message.id,
        event_name="message.end",
        payload={"message_id": str(message.id), "stop_reason": "background_error"},
    )
    return True


def _emit_background_failure_message(db: Session, *, thread: Thread, user_id: int) -> None:
    message_id = uuid4()
    message = Message(
        id=message_id,
        thread_id=thread.id,
        user_id=int(user_id),
        role="assistant",
        content=[{"type": "text", "text": BACKGROUND_FAILURE_TEXT}],
        meta={"error": BACKGROUND_FAILURE_ERROR},
    )
    db.add(message)
    db.flush()
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message_id,
        event_name="message.start",
        payload={"message_id": str(message_id), "role": "assistant"},
    )
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message_id,
        event_name="content.delta",
        payload={
            "message_id": str(message_id),
            "index": 0,
            "type": "text",
            "text_delta": BACKGROUND_FAILURE_TEXT,
        },
    )
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message_id,
        event_name="error",
        payload={"message_id": str(message_id), **BACKGROUND_FAILURE_ERROR, "retriable": True},
    )
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message_id,
        event_name="message.end",
        payload={"message_id": str(message_id), "stop_reason": "background_error"},
    )


def _finalize_background_failure(*, thread_id, user_id: int) -> None:
    with SessionLocal() as db:
        thread = db.scalar(
            select(Thread)
            .where(and_(Thread.id == thread_id, Thread.user_id == user_id))
            .with_for_update()
        )
        if thread is None:
            return
        latest_start = _latest_turn_start_event(db, thread_id=thread.id)
        if latest_start is None or latest_start.payload.get("role") != "assistant":
            _emit_background_failure_message(db, thread=thread, user_id=user_id)
        elif not _finalize_open_assistant_failure(db, thread=thread, start_event=latest_start):
            _emit_background_failure_message(db, thread=thread, user_id=user_id)
        db.commit()


async def run_turn_with_failure_guard(
    *,
    runner: Callable[..., Awaitable[None]],
    thread_id,
    user_id: int,
    user_message_id,
) -> None:
    try:
        await runner(thread_id=thread_id, user_id=user_id, user_message_id=user_message_id)
    except Exception:
        logger.exception("inline background turn failed")
        try:
            _finalize_background_failure(thread_id=thread_id, user_id=user_id)
        except Exception:
            logger.exception("inline background failure finalization failed")


def _is_force_inline_stream_error() -> bool:
    value = settings.agent_force_inline_stream_error
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _load_prompt_inputs(db: Session, *, thread_id, user_id: int) -> tuple[dict, list[Message]]:
    thread = db.scalar(select(Thread).where(and_(Thread.id == thread_id, Thread.user_id == user_id)))
    if thread is None or thread.kind not in ("inline", "home"):
        raise api_error(status.HTTP_404_NOT_FOUND, "thread_not_found", "会话不存在")
    if thread.kind == "home":
        snapshot = build_home_context_snapshot(db, user_id=user_id)
        snapshot["parent_thread_id"] = str(thread.id)
        snapshot["card_id"] = "home_sticky_composer"
        snapshot["source"] = "home"
    else:
        snapshot = _get_system_snapshot(db, thread_id=thread.id)
    messages = db.scalars(
        select(Message)
        .where(and_(Message.thread_id == thread.id, Message.role.in_(("user", "assistant"))))
        .order_by(Message.created_at.asc(), Message.id.asc())
    ).all()
    return snapshot, messages


def _create_assistant_placeholder(*, thread_id, user_id: int, user_message_id, prompt_meta: dict) -> UUID:
    assistant_id = uuid4()
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(and_(Thread.id == thread_id, Thread.user_id == user_id)).with_for_update())
        if thread is None:
            raise api_error(status.HTTP_404_NOT_FOUND, "thread_not_found", "会话不存在")
        message = Message(
            id=assistant_id,
            thread_id=thread.id,
            user_id=user_id,
            role="assistant",
            content=[],
            meta={
                **prompt_meta,
                "model": settings.deepseek_model,
                "context_snapshot_ref": str(user_message_id),
            },
        )
        db.add(message)
        db.flush()
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_id,
            event_name="message.start",
            payload={"message_id": str(assistant_id), "role": "assistant"},
        )
        db.commit()
    return assistant_id


def _emit_followup_actions(*, thread_id, assistant_message_id, source: str) -> None:
    actions = FOLLOWUP_ACTIONS.get(source) or FOLLOWUP_ACTIONS["practice"]
    _append_event(
        thread_id=thread_id,
        message_id=assistant_message_id,
        event_name="content.delta",
        payload={
            "message_id": str(assistant_message_id),
            "index": 1,
            "type": "followup_actions",
            "actions": actions,
        },
    )


def _finalize_assistant_success(
    *,
    thread_id,
    assistant_message_id,
    user_id: int,
    full_text: str,
    usage: dict,
    latency_ms: int,
    stop_reason: str = "complete",
    write_learning_activity: bool = True,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        existing_cards = [
            part
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "card"
        ]
        message.content = [{"type": "text", "text": full_text}, *existing_cards]
        meta = message.meta if isinstance(message.meta, dict) else {}
        message.meta = {**meta, "token_usage": usage, "latency_ms": int(latency_ms)}
        if write_learning_activity:
            db.add(
                LearningActivity(
                    user_id=user_id,
                    type="concept_explained",
                    ref_type="concept_explanation",
                    ref_id=str(assistant_message_id),
                    duration_ms=int(latency_ms),
                    alignment="ad_hoc_far",
                    occurred_at=now_utc(),
                )
            )
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="message.end",
            payload={
                "message_id": str(assistant_message_id),
                "stop_reason": stop_reason,
                "token_usage": usage,
                "latency_ms": int(latency_ms),
            },
        )
        db.commit()


def _finalize_assistant_error(
    *,
    thread_id,
    assistant_message_id,
    full_text: str,
    code: str,
    message_text: str,
    stop_reason: str,
    retriable: bool,
    tool_rounds: list[dict] | None = None,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        existing_cards = [
            part
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "card"
        ]
        message.content = [{"type": "text", "text": full_text}, *existing_cards]
        meta = message.meta if isinstance(message.meta, dict) else {}
        message.meta = {
            **meta,
            "error": {"code": code, "message": message_text},
            **({"tool_rounds": tool_rounds} if tool_rounds is not None else {}),
        }
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="error",
            payload={"message_id": str(assistant_message_id), "code": code, "message": message_text, "retriable": retriable},
        )
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="message.end",
            payload={"message_id": str(assistant_message_id), "stop_reason": stop_reason},
        )
        db.commit()


def _usage_add(total: dict, usage: dict | None) -> None:
    if not isinstance(usage, dict):
        return
    total["prompt"] = int(total.get("prompt") or 0) + int(usage.get("prompt") or 0)
    total["completion"] = int(total.get("completion") or 0) + int(usage.get("completion") or 0)


def _finalize_orchestrated_assistant(
    *,
    thread_id,
    assistant_message_id,
    full_text: str,
    usage: dict,
    latency_ms: int,
    tool_rounds: list[dict],
    stop_reason: str,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        existing_cards = [
            part
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "card"
        ]
        message.content = [{"type": "text", "text": full_text}, *existing_cards]
        meta = message.meta if isinstance(message.meta, dict) else {}
        message.meta = {
            **meta,
            "token_usage": usage,
            "latency_ms": int(latency_ms),
            "tool_rounds": tool_rounds,
        }
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="message.end",
            payload={
                "message_id": str(assistant_message_id),
                "stop_reason": stop_reason,
                "token_usage": usage,
                "latency_ms": int(latency_ms),
            },
        )
        db.commit()


async def run_orchestrated_turn(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        context_snapshot, history = _load_prompt_inputs(db, thread_id=thread_id, user_id=user_id)
        prompt_messages = build_orchestrated_prompt_messages(context_snapshot=context_snapshot, history=history)
        user_message = db.get(Message, UUID(str(user_message_id)))
        raw_user_text = _message_text(user_message) if user_message is not None else ""

    assistant_message_id = _create_assistant_placeholder(
        thread_id=thread_id,
        user_id=user_id,
        user_message_id=user_message_id,
        prompt_meta={
            "prompt_version": HOME_ORCHESTRATOR_PROMPT_VERSION,
            "home_orchestrator_version": HOME_ORCHESTRATOR_PROMPT_VERSION,
        },
    )
    accumulator = _TextAccumulator(
        min_chars=int(settings.inline_stream_flush_min_chars),
        interval_ms=int(settings.inline_stream_flush_interval_ms),
    )
    started_at = time.perf_counter()
    usage = {"prompt": 0, "completion": 0}
    tool_rounds: list[dict] = []
    tool_context_state = ToolContextState()
    stop_reason = "complete"
    cancel_event = turn_cancellation.register(thread_id)

    try:
        max_rounds = max(int(settings.tool_calling_max_rounds), 0)
        for round_num in range(1, max_rounds + 2):
            if cancel_event.is_set():
                stop_reason = "user_cancelled"
                break
            is_force_text_round = round_num == max_rounds + 1
            assembler = deepseek.ToolCallAssembler()
            finish_reason = None
            round_text_parts: list[str] = []
            async for chunk in deepseek.stream_chat_completion(
                messages=prompt_messages,
                timeout_seconds=int(settings.inline_llm_timeout_seconds),
                idle_timeout_seconds=int(settings.inline_llm_stream_idle_seconds),
                tools=None if is_force_text_round else to_deepseek_tools(),
                tool_choice="none" if is_force_text_round else None,
            ):
                if cancel_event.is_set():
                    stop_reason = "user_cancelled"
                    break
                _usage_add(usage, chunk.usage)
                if chunk.tool_call_delta is not None:
                    assembler.feed(chunk.tool_call_delta)
                if chunk.text_delta:
                    if is_force_text_round:
                        text_delta = accumulator.feed(chunk.text_delta)
                        _flush_text_delta(
                            thread_id=thread_id,
                            assistant_message_id=assistant_message_id,
                            text_delta=text_delta,
                        )
                    else:
                        round_text_parts.append(chunk.text_delta)
                if chunk.finish_reason:
                    finish_reason = chunk.finish_reason
            if stop_reason == "user_cancelled":
                break

            tool_calls = assembler.finalize()
            if finish_reason == "tool_calls" and tool_calls:
                if is_force_text_round:
                    stop_reason = "tool_rounds_exceeded"
                    break

                prompt_tool_calls = []
                tool_results = []
                for tool_call in tool_calls:
                    if cancel_event.is_set():
                        stop_reason = "user_cancelled"
                        break
                    tool_result, summary = await _execute_tool_call(
                        thread_id=thread_id,
                        assistant_message_id=assistant_message_id,
                        user_message_id=user_message_id,
                        caller_user_id=user_id,
                        round_num=round_num,
                        raw_tool_call=tool_call,
                        raw_user_text=raw_user_text,
                        tool_context_state=tool_context_state,
                    )
                    tool_rounds.append(summary)
                    prompt_tool_calls.append(
                        _tool_call_for_prompt(
                            tool_call_id=tool_result["tool_call_id"],
                            name=tool_result["name"],
                            arguments=tool_result["arguments"],
                        )
                    )
                    tool_results.append(tool_result)
                if stop_reason == "user_cancelled":
                    break

                prompt_messages.append({"role": "assistant", "content": "", "tool_calls": prompt_tool_calls})
                for tool_result in tool_results:
                    prompt_messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_result["tool_call_id"],
                            "content": _json_compact(
                                {
                                    "result": tool_result["result"],
                                    "error": tool_result["error"],
                                    "duration_ms": tool_result["duration_ms"],
                                }
                            ),
                        }
                    )
                continue
            if round_text_parts:
                text_delta = accumulator.feed("".join(round_text_parts))
                _flush_text_delta(
                    thread_id=thread_id,
                    assistant_message_id=assistant_message_id,
                    text_delta=text_delta,
                )
            tail = accumulator.drain()
            _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
            break

        full_text = accumulator.total_text()
        if stop_reason == "tool_rounds_exceeded" and not full_text.strip():
            fallback = "我调用了多次工具仍未得出明确答案，你可以换个问法再试一次"
            accumulator.feed(fallback)
            _flush_text_delta(
                thread_id=thread_id,
                assistant_message_id=assistant_message_id,
                text_delta=accumulator.drain(),
            )
            full_text = accumulator.total_text()
        if stop_reason == "user_cancelled":
            tail = accumulator.drain()
            _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
            full_text = accumulator.total_text()
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        if stop_reason != "user_cancelled":
            _emit_followup_actions(thread_id=thread_id, assistant_message_id=assistant_message_id, source="home")
        _finalize_orchestrated_assistant(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            full_text=full_text,
            usage=usage,
            latency_ms=latency_ms,
            tool_rounds=tool_rounds,
            stop_reason=stop_reason,
        )
    except deepseek.DeepSeekError as exc:
        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        _finalize_assistant_error(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            full_text=accumulator.total_text(),
            code=exc.code,
            message_text=exc.message,
            stop_reason="idle_timeout" if exc.code == "idle_timeout" else "llm_error",
            retriable=exc.code in {"idle_timeout", "timeout", "http_error"},
            tool_rounds=tool_rounds,
        )
    except Exception:
        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        _finalize_assistant_error(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            full_text=accumulator.total_text(),
            code="server_error",
            message_text="回复生成失败，请稍后重试",
            stop_reason="llm_error",
            retriable=True,
            tool_rounds=tool_rounds,
        )
    finally:
        turn_cancellation.unregister(thread_id)


async def run_inline_streaming_turn(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        context_snapshot, history = _load_prompt_inputs(db, thread_id=thread_id, user_id=user_id)
        prompt_messages = build_prompt_messages(context_snapshot=context_snapshot, history=history)

    assistant_message_id = _create_assistant_placeholder(
        thread_id=thread_id,
        user_id=user_id,
        user_message_id=user_message_id,
        prompt_meta={
            "prompt_version": CONCEPT_EXPLAIN_PROMPT_VERSION,
            "inline_prompt_version": CONCEPT_EXPLAIN_PROMPT_VERSION,
        },
    )
    accumulator = _TextAccumulator(
        min_chars=int(settings.inline_stream_flush_min_chars),
        interval_ms=int(settings.inline_stream_flush_interval_ms),
    )
    started_at = time.perf_counter()
    usage = {"prompt": 0, "completion": 0}
    stop_reason = "complete"
    cancel_event = turn_cancellation.register(thread_id)

    try:
        if _is_force_inline_stream_error():
            forced_text = FORCED_INLINE_ERROR_PARTIAL_TEXT
            accumulator.feed(forced_text)
            _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=accumulator.drain())
            raise deepseek.DeepSeekError("forced_inline_stream_error", "已强制模拟 inline 流式错误")

        async for chunk in deepseek.stream_chat_completion(
            messages=prompt_messages,
            timeout_seconds=int(settings.inline_llm_timeout_seconds),
            idle_timeout_seconds=int(settings.inline_llm_stream_idle_seconds),
        ):
            if cancel_event.is_set():
                stop_reason = "user_cancelled"
                break
            if chunk.usage is not None:
                usage = chunk.usage
            if chunk.text_delta:
                text_delta = accumulator.feed(chunk.text_delta)
                _flush_text_delta(
                    thread_id=thread_id,
                    assistant_message_id=assistant_message_id,
                    text_delta=text_delta,
                )

        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        full_text = accumulator.total_text()
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        if stop_reason != "user_cancelled":
            _emit_followup_actions(
                thread_id=thread_id,
                assistant_message_id=assistant_message_id,
                source=str(context_snapshot.get("source") or "practice"),
            )
        _finalize_assistant_success(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            user_id=user_id,
            full_text=full_text,
            usage=usage,
            latency_ms=latency_ms,
            stop_reason=stop_reason,
            write_learning_activity=stop_reason != "user_cancelled",
        )
    except deepseek.DeepSeekError as exc:
        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        _finalize_assistant_error(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            full_text=accumulator.total_text(),
            code=exc.code,
            message_text=exc.message,
            stop_reason="idle_timeout" if exc.code == "idle_timeout" else "llm_error",
            retriable=exc.code in {"idle_timeout", "timeout", "http_error"},
        )
    except Exception:
        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        _finalize_assistant_error(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            full_text=accumulator.total_text(),
            code="server_error",
            message_text="回复生成失败，请稍后重试",
            stop_reason="llm_error",
            retriable=True,
        )
    finally:
        turn_cancellation.unregister(thread_id)
