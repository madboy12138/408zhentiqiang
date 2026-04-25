from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.time import now_utc
from app.models import Message, Thread, ThreadEvent
from app.orchestrator.nodes.guard import validate_card_patch, validate_message_content


@dataclass(frozen=True)
class LocatedCard:
    message: Message
    card: dict


@dataclass(frozen=True)
class StreamEvent:
    seq: int
    event_name: str
    payload: dict


def iter_card_parts(message: Message):
    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "card":
            yield part


def build_message_events(*, message_id: str, role: str, content: list[dict]) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = [("message.start", {"message_id": message_id, "role": role})]
    for index, part in enumerate(content):
        part_type = part.get("type")
        if part_type == "card":
            events.append(("content.delta", {"index": index, "type": "card", "card": part}))
        elif part_type == "chips":
            events.append(("content.delta", {"index": index, "type": "chips", "chips": part}))
        else:
            events.append(("content.delta", {"index": index, "type": "text", "text": str(part.get("text") or "")}))
    events.append(("message.end", {"message_id": message_id, "stop_reason": "complete"}))
    return events


def build_chips_part(suggestions: list[dict], *, chip_set_id: str | None = None) -> dict:
    part: dict = {"type": "chips", "suggestions": suggestions}
    if chip_set_id:
        part["chip_set_id"] = chip_set_id
    return part


def emit_assistant_message(
    db: Session,
    *,
    thread: Thread,
    content: list[dict],
    meta: dict | None = None,
) -> list[StreamEvent]:
    validate_message_content(content)
    message_id = uuid4()
    message = Message(
        id=message_id,
        thread_id=thread.id,
        user_id=int(thread.user_id),
        role="assistant",
        content=content,
        meta=meta or {},
    )
    db.add(message)

    next_seq = int(thread.last_event_seq or 0)
    events: list[StreamEvent] = []
    for event_name, payload in build_message_events(message_id=str(message_id), role="assistant", content=content):
        next_seq += 1
        db.add(
            ThreadEvent(
                thread_id=thread.id,
                seq=next_seq,
                message_id=message_id,
                event_name=event_name,
                payload=payload,
            )
        )
        events.append(StreamEvent(seq=next_seq, event_name=event_name, payload=payload))

    thread.last_event_seq = next_seq
    db.flush()
    return events


def merge_card_patch(card: dict, patch: dict) -> dict:
    next_card = {**card}
    for key, value in patch.items():
        if key == "payload" and isinstance(value, dict):
            current_payload = next_card.get("payload")
            if not isinstance(current_payload, dict):
                current_payload = {}
            next_card["payload"] = {**current_payload, **value}
            continue
        next_card[key] = value
    return next_card


def patch_message_card(message: Message, *, card_id: UUID, patch: dict) -> dict:
    card_id_text = str(card_id)
    next_content = []
    patched_card: dict | None = None
    original_card: dict | None = None

    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "card" and str(part.get("card_id") or "") == card_id_text:
            original_card = part
            patched_card = merge_card_patch(part, patch)
            next_content.append(patched_card)
        else:
            next_content.append(part)

    if patched_card is None or original_card is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "card_not_found", "卡片不存在或不属于当前用户")

    validate_card_patch(original_card, patch)
    message.content = next_content
    return patched_card


def append_card_update_event(db: Session, *, message: Message, card_id: UUID, patch: dict) -> None:
    thread = db.scalar(select(Thread).where(Thread.id == message.thread_id).with_for_update())
    if thread is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "card_not_found", "卡片所属线程不存在")

    next_seq = int(thread.last_event_seq or 0) + 1
    db.add(
        ThreadEvent(
            thread_id=thread.id,
            seq=next_seq,
            message_id=message.id,
            event_name="card.update",
            payload={"card_id": str(card_id), "patch": patch, "updated_at": now_utc().isoformat()},
        )
    )
    thread.last_event_seq = next_seq
    db.flush()


def find_owned_card(db: Session, *, user_id: int, card_id: UUID) -> LocatedCard:
    card_id_text = str(card_id)
    messages = db.scalars(
        select(Message)
        .where(Message.user_id == user_id)
        .order_by(Message.created_at.asc())
        .with_for_update()
    ).all()
    for message in messages:
        for part in iter_card_parts(message):
            if str(part.get("card_id") or "") == card_id_text:
                return LocatedCard(message=message, card=part)

    raise api_error(status.HTTP_404_NOT_FOUND, "card_not_found", "卡片不存在或不属于当前用户")


def find_latest_card_by_type(db: Session, *, user_id: int, card_type: str) -> LocatedCard | None:
    messages = db.scalars(
        select(Message)
        .where(Message.user_id == user_id)
        .order_by(Message.created_at.desc())
        .with_for_update()
    ).all()
    for message in messages:
        for part in reversed(message.content or []):
            if isinstance(part, dict) and part.get("type") == "card" and part.get("card_type") == card_type:
                return LocatedCard(message=message, card=part)
    return None
