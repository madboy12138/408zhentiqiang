from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import select

from app.core.errors import api_error
from app.db.session import SessionLocal
from app.models import Thread, ThreadEvent
from app.orchestrator.state import AgentState
from app.services.thread_events import (
    StreamEvent,
    append_card_update_event,
    emit_assistant_message,
    find_owned_card,
    patch_message_card,
)


def _stream_event_data(event: StreamEvent) -> dict[str, Any]:
    return {"seq": event.seq, "event_name": event.event_name, "payload": event.payload}


def _thread_event_data(event: ThreadEvent | None) -> dict[str, Any] | None:
    if event is None:
        return None
    return {"seq": int(event.seq), "event_name": event.event_name, "payload": event.payload}


def _content_from_state(state: AgentState) -> list[dict]:
    content: list[dict] = []
    chat_message = str(state.get("chat_message") or "").strip()
    if chat_message:
        content.append({"type": "text", "text": chat_message})
    card = state.get("card")
    if isinstance(card, dict):
        content.append(card)
    cards = state.get("cards")
    if isinstance(cards, list):
        content.extend(item for item in cards if isinstance(item, dict))
    return content


def _load_thread(db, *, user_id: int, thread_id: str) -> Thread:
    try:
        thread_uuid = UUID(str(thread_id))
    except ValueError as exc:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "thread_id_invalid", "thread_id 无效") from exc
    thread = db.scalar(
        select(Thread)
        .where(Thread.id == thread_uuid, Thread.user_id == int(user_id))
        .with_for_update()
    )
    if thread is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "thread_not_found", "会话不存在")
    return thread


def _latest_event(db, *, thread_id: UUID) -> ThreadEvent | None:
    return db.scalar(
        select(ThreadEvent)
        .where(ThreadEvent.thread_id == thread_id)
        .order_by(ThreadEvent.seq.desc())
    )


def persist_node(state: AgentState) -> dict[str, Any]:
    user_id = int(state.get("user_id") or 0)
    if user_id <= 0:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "user_id_invalid", "user_id 无效")

    persisted_events: list[dict[str, Any]] = []
    update: dict[str, Any] = {}
    with SessionLocal() as db:
        try:
            card_patch = state.get("card_patch")
            card_id = state.get("card_id")
            if isinstance(card_patch, dict):
                if not card_id:
                    raise api_error(
                        status.HTTP_422_UNPROCESSABLE_ENTITY,
                        "card_id_required",
                        "card_patch 需要 card_id",
                    )
                card_uuid = UUID(str(card_id))
                located = find_owned_card(db, user_id=user_id, card_id=card_uuid)
                patched_card = patch_message_card(located.message, card_id=card_uuid, patch=card_patch)
                append_card_update_event(db, message=located.message, card_id=card_uuid, patch=card_patch)
                event = _latest_event(db, thread_id=located.message.thread_id)
                event_data = _thread_event_data(event)
                if event_data is not None:
                    persisted_events.append(event_data)
                update["card"] = patched_card
                update["thread_id"] = str(located.message.thread_id)

            content = _content_from_state(state)
            if content:
                thread_id = state.get("thread_id") or update.get("thread_id")
                if not thread_id:
                    raise api_error(
                        status.HTTP_422_UNPROCESSABLE_ENTITY,
                        "thread_id_required",
                        "message content 需要 thread_id",
                    )
                thread = _load_thread(db, user_id=user_id, thread_id=str(thread_id))
                events = emit_assistant_message(db, thread=thread, content=content)
                persisted_events.extend(_stream_event_data(event) for event in events)
                if events:
                    update["message_id"] = str(events[0].payload.get("message_id") or "")

            db.commit()
        except Exception:
            db.rollback()
            raise

    update["persisted_events"] = persisted_events
    return update
