from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import and_, select

from app.db.session import SessionLocal
from app.models import Message
from app.orchestrator.graph import build_agent_graph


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
        history = _conversation_history(messages, user_message_id=normalized_message_id)

    build_agent_graph().invoke(
        {
            "user_id": int(user_id),
            "thread_id": str(normalized_thread_id),
            "source": str(user_context.get("source") or "api"),
            "event_type": "user_message",
            "event": {
                "event_type": "user_message",
                "message_id": str(normalized_message_id),
                "text": input_text,
            },
            "input_text": input_text,
            "conversation_history": history,
            "user_context": user_context,
            "route": {"route_kind": "chat"},
        }
    )
