from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.models import Message, Thread, ThreadEvent
from app.services.home_context_service import build_home_context_snapshot
from app.services.inline.context import (
    _build_context_snapshot,
    _find_home_inline_thread,
    _find_inline_thread_for_card,
    _get_system_message,
    _title_from_snapshot,
)
from app.services.inline.events import _append_event_to_thread


MAX_INLINE_INPUT_CHARS = 2000


def create_or_get_inline_thread(
    db: Session,
    *,
    user_id: int,
    parent_thread_id,
    card_id: str,
    card: dict,
    source: str,
) -> Thread:
    parent = db.scalar(
        select(Thread)
        .where(
            and_(
                Thread.id == parent_thread_id,
                Thread.user_id == user_id,
                Thread.kind.in_(("home", "practice", "review")),
            )
        )
        .with_for_update()
    )
    if parent is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "parent_thread_not_found", "父会话不存在")

    existing = (
        _find_home_inline_thread(db, parent_thread_id=parent.id)
        if source == "home"
        else _find_inline_thread_for_card(db, parent_thread_id=parent.id, card_id=card_id)
    )
    if existing is not None:
        return existing

    snapshot = _build_context_snapshot(
        db,
        user_id=user_id,
        parent_thread_id=parent.id,
        card_id=card_id,
        card=card,
        source=source,
    )
    thread = Thread(user_id=user_id, kind="inline", parent_thread_id=parent.id, title=_title_from_snapshot(snapshot))
    db.add(thread)
    db.flush()
    db.add(
        Message(
            thread_id=thread.id,
            user_id=user_id,
            role="system",
            content=[],
            meta={"context_snapshot": snapshot},
        )
    )
    db.flush()
    return thread


def create_or_get_home_inline_thread(
    db: Session,
    *,
    user_id: int,
    parent_thread_id,
) -> Thread:
    parent = db.scalar(
        select(Thread)
        .where(
            and_(
                Thread.id == parent_thread_id,
                Thread.user_id == user_id,
                Thread.kind == "home",
            )
        )
        .with_for_update()
    )
    if parent is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "parent_thread_not_found", "工作台会话不存在")

    existing = _find_home_inline_thread(db, parent_thread_id=parent.id)
    if existing is not None:
        return existing

    snapshot = build_home_context_snapshot(db, user_id=user_id)
    snapshot["parent_thread_id"] = str(parent.id)
    snapshot["card_id"] = "home_sticky_composer"
    thread = Thread(user_id=user_id, kind="inline", parent_thread_id=parent.id, title=_title_from_snapshot(snapshot))
    db.add(thread)
    db.flush()
    db.add(
        Message(
            thread_id=thread.id,
            user_id=user_id,
            role="system",
            content=[],
            meta={"context_snapshot": snapshot},
        )
    )
    db.flush()
    return thread


def has_in_progress_turn(db: Session, *, thread_id) -> bool:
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
    latest_start = next(
        (
            event
            for event in start_events
            if isinstance(event.payload, dict)
            and event.payload.get("role") in {"user", "assistant"}
        ),
        None,
    )
    if latest_start is None:
        return False
    if latest_start.payload.get("role") == "user":
        return True
    end_event = db.scalar(
        select(ThreadEvent)
        .where(
            and_(
                ThreadEvent.thread_id == thread_id,
                ThreadEvent.message_id == latest_start.message_id,
                ThreadEvent.event_name == "message.end",
            )
        )
        .limit(1)
    )
    return end_event is None


def extract_inline_text(content: list[dict]) -> str:
    if not isinstance(content, list):
        raise api_error(status.HTTP_400_BAD_REQUEST, "invalid_request", "content 形态不合法")
    texts: list[str] = []
    for part in content:
        if not isinstance(part, dict) or part.get("type") != "text":
            raise api_error(status.HTTP_400_BAD_REQUEST, "invalid_request", "content 形态不合法")
        texts.append(str(part.get("text") or ""))
    text = "".join(texts).strip()
    if not text:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "empty_content", "请输入问题")
    if len(text) > MAX_INLINE_INPUT_CHARS:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "content_too_long", "问题最多 2000 字")
    return text


def extract_inline_client_meta(content: list[dict]) -> dict:
    if not isinstance(content, list):
        return {}
    for part in content:
        if not isinstance(part, dict) or part.get("type") != "text":
            continue
        source_chip_id = str(part.get("source_chip_id") or "").strip()
        source_chip_set_id = str(part.get("source_chip_set_id") or "").strip()
        if source_chip_id or source_chip_set_id:
            return {
                "source_chip_id": source_chip_id,
                "source_chip_set_id": source_chip_set_id,
            }
    return {}


def write_user_message(
    db: Session,
    *,
    thread: Thread,
    text: str,
    context_snapshot: dict,
    client_meta: dict | None = None,
) -> Message:
    try:
        system_message = _get_system_message(db, thread_id=thread.id)
    except HTTPException:
        system_message = None
    has_prior_user_message = (
        db.scalar(
            select(Message.id)
            .where(and_(Message.thread_id == thread.id, Message.role == "user"))
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(1)
        )
        is not None
    )
    if has_prior_user_message and system_message is not None:
        context_meta = {"context_snapshot_ref": str(system_message.id)}
    else:
        context_meta = {"context_snapshot": context_snapshot}
    if client_meta:
        context_meta["client"] = client_meta
    message = Message(
        thread_id=thread.id,
        user_id=int(thread.user_id),
        role="user",
        content=[{"type": "text", "text": text}],
        meta=context_meta,
    )
    db.add(message)
    db.flush()
    message_id = str(message.id)
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message.id,
        event_name="message.start",
        payload={"message_id": message_id, "role": "user", "meta": context_meta},
    )
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message.id,
        event_name="content.delta",
        payload={"message_id": message_id, "index": 0, "type": "text", "text_delta": text},
    )
    _append_event_to_thread(
        db,
        thread=thread,
        message_id=message.id,
        event_name="message.end",
        payload={"message_id": message_id, "stop_reason": "complete"},
    )
    return message
