from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.models import Message, SelfAssessment, Thread, ThreadEvent
from app.services.diagnostic_service import build_diagnostic_card
from app.services.greeting_service import maybe_build_daily_greeting_card
from app.services.onboarding_service import build_onboarding_welcome_card, derive_onboarding_stage
from app.services.plan_service import load_latest_plan_card


WELCOME_TEXT = "欢迎使用 408 备考 Agent。先用 30 秒做个自评，让我了解你的基础。"
SELF_ASSESSMENT_CARD_TYPE = "self_assessment"
SELF_ASSESSMENT_CARD_VERSION = "1.0"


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


def _serialize_datetime(value: datetime | None) -> str:
    resolved = value or datetime.now(UTC)
    if resolved.tzinfo is None:
        resolved = resolved.replace(tzinfo=UTC)
    return resolved.isoformat()


def _build_completed_self_assessment_payload(rows: list[SelfAssessment]) -> dict | None:
    by_section = {row.section: row for row in rows}
    if not all(section in by_section for section in SECTIONS):
        return None

    first = by_section[SECTIONS[0]]
    return {
        "subjects": list(SECTIONS),
        "entries": {
            section: {
                "level": by_section[section].self_level,
                "notes": by_section[section].notes,
            }
            for section in SECTIONS
        },
        "submitted_at": _serialize_datetime(first.submitted_at),
        "self_assessment_id": str(first.id),
    }


def _load_self_assessment_card_payload(db: Session, *, user_id: int) -> tuple[str, dict, list[dict]]:
    rows = db.scalars(
        select(SelfAssessment).where(
            and_(
                SelfAssessment.user_id == user_id,
                SelfAssessment.exam_code == SELF_ASSESSMENT_EXAM_CODE,
            )
        )
    ).all()
    completed_payload = _build_completed_self_assessment_payload(rows)
    if completed_payload is not None:
        return "completed", completed_payload, []

    return (
        "active",
        {
            "subjects": list(SECTIONS),
            "entries": {},
        },
        [
            {
                "action_id": "submit",
                "label": "提交自评",
                "kind": "primary",
                "handler": "server",
            }
        ],
    )


def _build_self_assessment_card(db: Session, *, user_id: int) -> dict:
    state, payload, actions = _load_self_assessment_card_payload(db, user_id=user_id)
    return {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": SELF_ASSESSMENT_CARD_TYPE,
        "card_version": SELF_ASSESSMENT_CARD_VERSION,
        "state": state,
        "payload": payload,
        "actions": actions,
        "meta": {
            "source": "system",
            "journey": "journey_1_onboarding",
            "exam_code": SELF_ASSESSMENT_EXAM_CODE,
        },
    }


def _build_message_events(*, message_id: str, role: str, content: list[dict]) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = [("message.start", {"message_id": message_id, "role": role})]
    for index, part in enumerate(content):
        if part.get("type") == "card":
            events.append(("content.delta", {"index": index, "type": "card", "card": part}))
        else:
            events.append(("content.delta", {"index": index, "type": "text", "text": str(part.get("text") or "")}))
    events.append(("message.end", {"message_id": message_id, "stop_reason": "complete"}))
    return events


def _emit_assistant_message(db: Session, *, thread: Thread, content: list[dict]) -> list[StreamEvent]:
    message_id = uuid4()
    message = Message(
        id=message_id,
        thread_id=thread.id,
        user_id=int(thread.user_id),
        role="assistant",
        content=content,
        meta={},
    )
    db.add(message)

    next_seq = int(thread.last_event_seq or 0)
    events: list[StreamEvent] = []
    for event_name, payload in _build_message_events(message_id=str(message_id), role="assistant", content=content):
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


def ensure_initial_home_messages(db: Session, *, thread: Thread) -> list[StreamEvent]:
    if thread.kind != "home":
        return []

    user_id = int(thread.user_id)
    stage = derive_onboarding_stage(db, user_id=user_id)

    if stage.name == "completed":
        greeting_card = maybe_build_daily_greeting_card(db, user_id=user_id)
        if greeting_card is None:
            return []
        return _emit_assistant_message(db, thread=thread, content=[greeting_card])

    if int(thread.last_event_seq or 0) > 0:
        return []

    events: list[StreamEvent] = []
    events.extend(_emit_assistant_message(db, thread=thread, content=[{"type": "text", "text": WELCOME_TEXT}]))
    events.extend(
        _emit_assistant_message(
            db,
            thread=thread,
            content=[build_onboarding_welcome_card(stage.name)],
        )
    )

    if stage.name == "diagnostic":
        events.extend(_emit_assistant_message(db, thread=thread, content=[build_diagnostic_card(db, user_id=user_id)]))
        return events

    if stage.name == "plan":
        plan_card = load_latest_plan_card(db, user_id=user_id)
        if plan_card is not None:
            events.extend(_emit_assistant_message(db, thread=thread, content=[plan_card]))
        return events

    events.extend(
        _emit_assistant_message(
            db,
            thread=thread,
            content=[_build_self_assessment_card(db, user_id=user_id)],
        )
    )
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
            ensure_initial_home_messages(db, thread=thread)
        events = collect_stream_events(db, thread=thread, last_event_id=last_event_id)
        db.commit()
        return events
    except Exception:
        db.rollback()
        raise
