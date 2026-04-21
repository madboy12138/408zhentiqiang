from __future__ import annotations

import json
import time
from dataclasses import dataclass
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Message, Thread, ThreadEvent


@dataclass(frozen=True)
class StreamEvent:
    seq: int
    event_name: str
    payload: dict


def serialize_thread(thread: Thread) -> dict:
    return {
        "id": str(thread.id),
        "user_id": int(thread.user_id),
        "kind": thread.kind,
        "parent_thread_id": str(thread.parent_thread_id) if thread.parent_thread_id else None,
        "title": thread.title,
        "created_at": thread.created_at,
    }


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="thread not found")


def get_owned_thread(db: Session, *, thread_id, user_id: int) -> Thread:
    thread = db.scalar(select(Thread).where(and_(Thread.id == thread_id, Thread.user_id == user_id)))
    if not thread:
        raise _not_found()
    return thread


def create_or_get_thread(db: Session, *, user_id: int, kind: str, client: str | None = None) -> Thread:
    if kind != "home":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "unsupported_thread_kind", "message": "Slice 1 只支持 home thread"},
        )

    if kind == "home":
        existing = db.scalar(select(Thread).where(Thread.user_id == user_id, Thread.kind == "home"))
        if existing:
            return existing

    thread = Thread(user_id=user_id, kind=kind, parent_thread_id=None, title=None)
    db.add(thread)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Thread).where(Thread.user_id == user_id, Thread.kind == "home"))
        if existing:
            return existing
        raise
    db.refresh(thread)
    return thread


def _build_echo_parts(*, message_id: str, text: str) -> list[tuple[str, dict]]:
    return [
        ("message.start", {"message_id": message_id, "role": "assistant"}),
        ("content.delta", {"index": 0, "type": "text", "text": text}),
        ("message.end", {"message_id": message_id, "stop_reason": "complete"}),
    ]


def ensure_initial_home_echo(db: Session, *, thread: Thread) -> list[StreamEvent]:
    if thread.kind != "home":
        return []

    if int(thread.last_event_seq or 0) > 0:
        return []

    message_id = uuid4()
    text = f"hello, user_id={int(thread.user_id)}"
    parts = _build_echo_parts(message_id=str(message_id), text=text)
    next_seq = int(thread.last_event_seq)

    message = Message(
        id=message_id,
        thread_id=thread.id,
        user_id=int(thread.user_id),
        role="assistant",
        content=[{"type": "text", "text": text}],
        meta={},
    )
    db.add(message)

    events: list[StreamEvent] = []
    for event_name, payload in parts:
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


def collect_stream_events(
    db: Session,
    *,
    thread: Thread,
    last_event_id: int | None,
) -> list[StreamEvent]:
    after_seq = int(last_event_id or 0)
    query = (
        select(ThreadEvent)
        .where(ThreadEvent.thread_id == thread.id)
        .where(ThreadEvent.seq > after_seq)
        .order_by(ThreadEvent.seq.asc())
    )
    rows = db.scalars(query).all()
    return [StreamEvent(seq=row.seq, event_name=row.event_name, payload=row.payload) for row in rows]


def format_sse_event(*, seq: int | None = None, event_name: str, payload: dict) -> str:
    lines: list[str] = []
    if seq is not None:
        lines.append(f"id: {seq}")
    lines.append(f"event: {event_name}")
    lines.append(f"data: {json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}")
    return "\n".join(lines) + "\n\n"


def build_thread_stream(
    db: Session,
    *,
    thread_id,
    user_id: int,
    last_event_id: int | None,
):
    try:
        thread = db.scalar(
            select(Thread)
            .where(Thread.id == thread_id, Thread.user_id == user_id)
            .with_for_update()
        )
        if not thread:
            db.rollback()
            raise _not_found()
        if last_event_id is None:
            ensure_initial_home_echo(db, thread=thread)
        events = collect_stream_events(db, thread=thread, last_event_id=last_event_id)
        db.commit()
        return events
    except Exception:
        db.rollback()
        raise


def iter_thread_stream(events: list[StreamEvent], *, heartbeat_seconds: int = 15):
    for event in events:
        yield format_sse_event(seq=event.seq, event_name=event.event_name, payload=event.payload)

    if heartbeat_seconds <= 0:
        return

    while True:
        time.sleep(heartbeat_seconds)
        yield ": ping\n\n"
