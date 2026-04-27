from __future__ import annotations

from typing import Any
from uuid import UUID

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
from app.services.thread_events import find_owned_card


MAX_INLINE_INPUT_CHARS = 2000
MAX_SOURCE_CARD_STRING_CHARS = 1200
MAX_SOURCE_CARD_LIST_ITEMS = 16
MAX_SOURCE_CARD_DEPTH = 4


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
        source_card_id = str(part.get("source_card_id") or "").strip()
        source_card_type = str(part.get("source_card_type") or "").strip()
        meta = {
            "source_chip_id": source_chip_id,
            "source_chip_set_id": source_chip_set_id,
            "source_card_id": source_card_id,
            "source_card_type": source_card_type,
        }
        return {key: value for key, value in meta.items() if value}
    return {}


def _compact_text(value: Any, *, max_chars: int = MAX_SOURCE_CARD_STRING_CHARS) -> str:
    text = str(value or "")
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}...[truncated]"


def _compact_value(value: Any, *, depth: int = 0) -> Any:
    if depth >= MAX_SOURCE_CARD_DEPTH:
        if isinstance(value, str):
            return _compact_text(value, max_chars=240)
        if isinstance(value, int | float | bool) or value is None:
            return value
        return _compact_text(value, max_chars=240)
    if isinstance(value, str):
        return _compact_text(value)
    if isinstance(value, int | float | bool) or value is None:
        return value
    if isinstance(value, list):
        compacted = [_compact_value(item, depth=depth + 1) for item in value[:MAX_SOURCE_CARD_LIST_ITEMS]]
        if len(value) > MAX_SOURCE_CARD_LIST_ITEMS:
            compacted.append({"truncated_items": len(value) - MAX_SOURCE_CARD_LIST_ITEMS})
        return compacted
    if isinstance(value, dict):
        return {str(key): _compact_value(item, depth=depth + 1) for key, item in value.items()}
    return _compact_text(value)


def compact_source_card(card: dict) -> dict:
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    compacted = {
        "type": "card",
        "card_id": str(card.get("card_id") or ""),
        "card_type": str(card.get("card_type") or ""),
        "card_version": str(card.get("card_version") or ""),
        "state": str(card.get("state") or ""),
        "payload": _compact_value(payload),
        "context_truncated": True,
    }
    actions = card.get("actions")
    if isinstance(actions, list):
        compacted["actions"] = [
            {
                "action_id": str(action.get("action_id") or ""),
                "label": str(action.get("label") or ""),
            }
            for action in actions
            if isinstance(action, dict)
        ][:MAX_SOURCE_CARD_LIST_ITEMS]
    return compacted


def resolve_source_card_context(db: Session, *, user_id: int, client_meta: dict | None) -> dict | None:
    source_card_id = str((client_meta or {}).get("source_card_id") or "").strip()
    if not source_card_id:
        return None
    try:
        card_uuid = UUID(source_card_id)
    except ValueError:
        return None
    try:
        located = find_owned_card(db, user_id=user_id, card_id=card_uuid)
    except HTTPException:
        return None
    card = located.card
    expected_type = str((client_meta or {}).get("source_card_type") or "").strip()
    if expected_type and str(card.get("card_type") or "") != expected_type:
        return None
    return compact_source_card(card)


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
