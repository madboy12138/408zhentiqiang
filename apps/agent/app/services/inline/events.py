from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import Message, Thread, ThreadEvent
from app.orchestrator.nodes.guard import validate_card_part
from app.services.thread_events import append_card_update_event, patch_message_card


def _append_event_to_thread(
    db: Session,
    *,
    thread: Thread,
    message_id,
    event_name: str,
    payload: dict,
) -> None:
    next_seq = int(thread.last_event_seq or 0) + 1
    db.add(
        ThreadEvent(
            thread_id=thread.id,
            seq=next_seq,
            message_id=message_id,
            event_name=event_name,
            payload=payload,
        )
    )
    thread.last_event_seq = next_seq
    db.flush()


def _append_event(
    *,
    thread_id,
    message_id,
    event_name: str,
    payload: dict,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        if thread is None:
            return
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=message_id,
            event_name=event_name,
            payload=payload,
        )
        db.commit()


def _flush_text_delta(*, thread_id, assistant_message_id, text_delta: str) -> None:
    if not text_delta:
        return
    _append_event(
        thread_id=thread_id,
        message_id=assistant_message_id,
        event_name="content.delta",
        payload={
            "message_id": str(assistant_message_id),
            "index": 0,
            "type": "text",
            "text_delta": text_delta,
        },
    )


def _emit_tool_call_event(
    *,
    thread_id,
    assistant_message_id,
    tool_call_id: str,
    name: str,
    arguments: dict,
    round_num: int,
) -> None:
    _append_event(
        thread_id=thread_id,
        message_id=assistant_message_id,
        event_name="tool.call",
        payload={
            "message_id": str(assistant_message_id),
            "tool_call_id": tool_call_id,
            "name": name,
            "arguments": arguments,
            "round": int(round_num),
        },
    )


def _emit_tool_result_event(
    *,
    thread_id,
    assistant_message_id,
    tool_call_id: str,
    result: dict | None,
    error: dict | None,
    duration_ms: int,
) -> None:
    _append_event(
        thread_id=thread_id,
        message_id=assistant_message_id,
        event_name="tool.result",
        payload={
            "message_id": str(assistant_message_id),
            "tool_call_id": tool_call_id,
            "result": result,
            "error": error,
            "duration_ms": int(duration_ms),
        },
    )


def _emit_card_part_event(*, thread_id, assistant_message_id, card: dict) -> None:
    card_payload = card if isinstance(card, dict) else {}
    if not card_payload.get("card_id"):
        card_payload["card_id"] = str(uuid4())
    card_payload["type"] = "card"
    validate_card_part(card_payload)
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        existing_content = message.content if isinstance(message.content, list) else []
        existing_card_count = sum(
            1 for part in existing_content if isinstance(part, dict) and part.get("type") == "card"
        )
        event_index = existing_card_count + 1
        if not any(
            isinstance(part, dict)
            and part.get("type") == "card"
            and str(part.get("card_id") or "") == str(card_payload.get("card_id") or "")
            for part in existing_content
        ):
            message.content = [*existing_content, card_payload]
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="content.delta",
            payload={
                "message_id": str(assistant_message_id),
                "index": event_index,
                "type": "card",
                "card": card_payload,
            },
        )
        db.commit()


def _emit_card_patch_event(*, assistant_message_id, card_id: str, patch: dict) -> bool:
    try:
        card_uuid = UUID(str(card_id))
    except (TypeError, ValueError):
        return False
    with SessionLocal() as db:
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if message is None:
            return False
        patch_message_card(message, card_id=card_uuid, patch=patch)
        append_card_update_event(db, message=message, card_id=card_uuid, patch=patch)
        db.commit()
    return True
