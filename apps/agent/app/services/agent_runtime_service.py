from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

import anyio.to_thread
from sqlalchemy import and_, select

from app.db.session import SessionLocal
from app.models import Message, Thread, ThreadEvent
from app.orchestrator.graph import build_agent_graph
from app.services.inline_service import _create_assistant_placeholder
from app.services.plan import load_latest_plan_card


logger = logging.getLogger(__name__)


def _part_text(part: Any) -> str:
    if not isinstance(part, dict):
        return ""
    if part.get("type") != "text":
        return ""
    return str(part.get("text") or part.get("text_delta") or "").strip()


def _message_text(message: Message | None) -> str:
    if message is None:
        return ""
    return "\n".join(
        text
        for text in (_part_text(part) for part in (message.content or []))
        if text
    ).strip()


def _context_snapshot(message: Message | None) -> dict[str, Any]:
    meta = message.meta if message is not None and isinstance(message.meta, dict) else {}
    snapshot = meta.get("context_snapshot")
    return dict(snapshot) if isinstance(snapshot, dict) else {}


def _is_plan_card_request(text: str) -> bool:
    normalized = str(text or "").strip()
    if not normalized:
        return False
    if "学习计划" in normalized:
        return any(token in normalized for token in ("看", "看看", "看下", "打开", "给我", "我的", "计划"))
    return "计划" in normalized and any(token in normalized for token in ("看", "看看", "看下", "打开", "我的"))


def _requested_card_for_input(db, *, user_id: int, input_text: str) -> dict[str, Any] | None:
    if _is_plan_card_request(input_text):
        return load_latest_plan_card(db, user_id=user_id)
    return None


def _conversation_history(messages: list[Message], *, user_message_id: UUID) -> list[dict[str, str]]:
    history: list[dict[str, str]] = []
    for message in messages:
        if message.id == user_message_id:
            break
        if message.role not in {"user", "assistant"}:
            continue
        text = _message_text(message)
        if text:
            history.append({"role": message.role, "content": text})
    return history[-8:]


def _state_has_content(state: dict[str, Any] | None) -> bool:
    if not isinstance(state, dict):
        return False
    if str(state.get("chat_message") or "").strip():
        return True
    if isinstance(state.get("card"), dict):
        return True
    cards = state.get("cards")
    return isinstance(cards, list) and any(isinstance(item, dict) for item in cards)


def _route_kind_from_state(state: dict[str, Any] | None) -> str:
    if not isinstance(state, dict):
        return ""
    route_kind = state.get("route_kind")
    if isinstance(route_kind, str) and route_kind:
        return route_kind
    route = state.get("route")
    if isinstance(route, dict):
        return str(route.get("route_kind") or route.get("kind") or route.get("route") or "")
    return str(route or "")


def _empty_turn_stop_reason(state: dict[str, Any] | None) -> str:
    if not isinstance(state, dict):
        return "complete"
    deferred_reason = str(state.get("deferred_reason") or "")
    if state.get("immersion_lock") or deferred_reason.startswith("immersion_lock"):
        return "blocked"
    if state.get("deferred") or _route_kind_from_state(state) == "defer":
        return "deferred"
    return "complete"


def _message_end_exists(db, *, thread_id: UUID, message_id: UUID) -> bool:
    return (
        db.scalar(
            select(ThreadEvent)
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


def _emit_placeholder_message_end(
    *,
    thread_id: UUID,
    user_id: int,
    assistant_message_id: UUID,
    stop_reason: str,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(
            select(Thread)
            .where(and_(Thread.id == thread_id, Thread.user_id == int(user_id)))
            .with_for_update()
        )
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        if message.thread_id != thread.id or int(message.user_id) != int(user_id):
            return
        if _message_end_exists(db, thread_id=thread.id, message_id=assistant_message_id):
            return

        next_seq = int(thread.last_event_seq or 0) + 1
        db.add(
            ThreadEvent(
                thread_id=thread.id,
                seq=next_seq,
                message_id=assistant_message_id,
                event_name="message.end",
                payload={"message_id": str(assistant_message_id), "stop_reason": stop_reason},
            )
        )
        thread.last_event_seq = next_seq
        db.commit()


async def run_agent_runtime_v2_turn(*, thread_id, user_id: int, user_message_id) -> None:
    normalized_thread_id = UUID(str(thread_id))
    normalized_message_id = UUID(str(user_message_id))
    with SessionLocal() as db:
        messages = db.scalars(
            select(Message)
            .where(
                and_(
                    Message.thread_id == normalized_thread_id,
                    Message.user_id == int(user_id),
                    Message.role.in_(("user", "assistant")),
                )
            )
            .order_by(Message.created_at.asc(), Message.id.asc())
        ).all()
        user_message = next((message for message in messages if message.id == normalized_message_id), None)
        input_text = _message_text(user_message)
        user_context = _context_snapshot(user_message)
        current_card = user_context.get("source_card") if isinstance(user_context.get("source_card"), dict) else {}
        history = _conversation_history(messages, user_message_id=normalized_message_id)
        requested_card = _requested_card_for_input(db, user_id=int(user_id), input_text=input_text)

    source_card_id = str(current_card.get("card_id") or user_context.get("source_card_id") or "").strip()
    placeholder_meta = {"prompt_version": "agent_runtime_v2", "agent_runtime": "v2"}
    if source_card_id:
        placeholder_meta["source_card_id"] = source_card_id
        placeholder_meta["source_card_type"] = str(current_card.get("card_type") or user_context.get("source_card_type") or "")
    assistant_message_id = _create_assistant_placeholder(
        thread_id=normalized_thread_id,
        user_id=int(user_id),
        user_message_id=normalized_message_id,
        prompt_meta=placeholder_meta,
    )
    initial_state = {
        "user_id": int(user_id),
        "thread_id": str(normalized_thread_id),
        "source": str(user_context.get("source") or "api"),
        "event_type": "user_message",
        "event": {
            "event_type": "user_message",
            "message_id": str(normalized_message_id),
            "text": input_text,
            **({"source_card_id": source_card_id} if source_card_id else {}),
        },
        "input_text": input_text,
        "conversation_history": history,
        "user_context": user_context,
        "current_card": current_card,
        **({"source_card_id": source_card_id} if source_card_id else {}),
        "placeholder_message_id": str(assistant_message_id),
    }
    if isinstance(requested_card, dict):
        card_type = str(requested_card.get("card_type") or "")
        initial_state.update(
            {
                "route_kind": "generate_card",
                "route": {
                    "route_kind": "generate_card",
                    "target_card_type": card_type,
                    "reason": "deterministic:requested_existing_card",
                },
                "target_card_type": card_type,
                "card": requested_card,
            }
        )
        logger.info(
            "agent_runtime_v2_preloaded_card user_id=%s route_kind=generate_card card_type=%s",
            user_id,
            card_type,
        )

    try:
        final_state = await anyio.to_thread.run_sync(lambda: build_agent_graph().invoke(initial_state))
    except Exception:
        logger.exception("agent runtime v2 graph failed")
        _emit_placeholder_message_end(
            thread_id=normalized_thread_id,
            user_id=int(user_id),
            assistant_message_id=assistant_message_id,
            stop_reason="error",
        )
        return

    if _state_has_content(final_state):
        return
    _emit_placeholder_message_end(
        thread_id=normalized_thread_id,
        user_id=int(user_id),
        assistant_message_id=assistant_message_id,
        stop_reason=_empty_turn_stop_reason(final_state),
    )
