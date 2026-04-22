from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import api_error
from app.models import Message, Thread, WrongBookItem
from app.services.home_context_service import build_home_context_snapshot


def _truncate(value: str | None, max_chars: int) -> str:
    text = str(value or "")
    limit = max(int(max_chars or 0), 0)
    if limit <= 0 or len(text) <= limit:
        return text
    return f"{text[:limit]}…"


def _title_from_snapshot(snapshot: dict) -> str:
    if snapshot.get("source") == "home":
        return "自由追问"
    title = str(snapshot.get("stem") or snapshot.get("question_uid") or "题目追问")
    return _truncate(title, 40)


def _normalize_options(raw_options) -> list[dict]:
    if not isinstance(raw_options, list):
        return []
    options = []
    for option in raw_options:
        if not isinstance(option, dict):
            continue
        key = str(option.get("key") or "").strip()
        text = str(option.get("text") or option.get("content") or "").strip()
        if key or text:
            options.append({"key": key, "text": text})
    return options


def _extract_payload(card: dict) -> dict:
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    if not payload:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "card_payload_invalid", "题卡内容不完整")
    return payload


def _build_context_snapshot(
    db: Session,
    *,
    user_id: int,
    parent_thread_id,
    card_id: str,
    card: dict,
    source: str,
) -> dict:
    if source == "home":
        snapshot = build_home_context_snapshot(db, user_id=user_id)
        snapshot["parent_thread_id"] = str(parent_thread_id)
        snapshot["card_id"] = str(card_id)
        return snapshot

    payload = _extract_payload(card)
    question_uid = str(payload.get("question_uid") or "").strip()
    if not question_uid:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "question_uid_required", "题目信息不完整")

    snapshot = {
        "source": source,
        "card_id": str(card_id),
        "parent_thread_id": str(parent_thread_id),
        "question_uid": question_uid,
        "exam_code": str(payload.get("exam_code") or "").strip(),
        "section": str(payload.get("section") or "").strip().upper(),
        "stem": _truncate(payload.get("stem"), int(settings.inline_context_stem_max_chars)),
        "options": _normalize_options(payload.get("options")),
        "correct_answer": str(payload.get("correct_answer") or payload.get("answer") or "").strip(),
        "user_answer": str(payload.get("selected") or "").strip(),
        "is_correct": bool(payload.get("correct")),
        "point_ids": [str(item) for item in (payload.get("point_ids") or []) if str(item).strip()],
        "analysis": _truncate(payload.get("analysis"), int(settings.inline_context_analysis_max_chars)),
    }

    if source == "review":
        wrong_book_item_id = int(payload.get("wrong_book_item_id") or 0)
        item = None
        if wrong_book_item_id > 0:
            item = db.scalar(
                select(WrongBookItem).where(
                    and_(WrongBookItem.id == wrong_book_item_id, WrongBookItem.user_id == user_id)
                )
            )
        snapshot.update(
            {
                "wrong_book_item_id": wrong_book_item_id or None,
                "review_count": int(item.review_count or 0) if item is not None else None,
                "consecutive_correct": int(item.consecutive_correct or 0) if item is not None else None,
                "previous_answer_snapshot": payload.get("previous_attempt")
                if isinstance(payload.get("previous_attempt"), dict)
                else None,
            }
        )
    else:
        snapshot.update(
            {
                "wrong_book_item_id": None,
                "review_count": None,
                "consecutive_correct": None,
                "previous_answer_snapshot": None,
            }
        )

    return snapshot


def _get_system_message(db: Session, *, thread_id) -> Message:
    row = db.scalar(
        select(Message)
        .where(and_(Message.thread_id == thread_id, Message.role == "system"))
        .order_by(Message.created_at.asc(), Message.id.asc())
        .limit(1)
    )
    if row is None:
        raise api_error(status.HTTP_409_CONFLICT, "inline_context_missing", "追问上下文不存在")
    return row


def _get_system_snapshot(db: Session, *, thread_id) -> dict:
    row = _get_system_message(db, thread_id=thread_id)
    meta = row.meta if isinstance(row.meta, dict) else {}
    snapshot = meta.get("context_snapshot") if isinstance(meta.get("context_snapshot"), dict) else None
    if not snapshot:
        raise api_error(status.HTTP_409_CONFLICT, "inline_context_missing", "追问上下文不存在")
    return snapshot


def load_context_snapshot(db: Session, *, thread_id) -> dict:
    return _get_system_snapshot(db, thread_id=thread_id)


def _find_inline_thread_for_card(db: Session, *, parent_thread_id, card_id: str) -> Thread | None:
    candidates = db.scalars(
        select(Thread)
        .where(and_(Thread.parent_thread_id == parent_thread_id, Thread.kind == "inline"))
        .order_by(Thread.created_at.asc())
    ).all()
    for thread in candidates:
        try:
            snapshot = _get_system_snapshot(db, thread_id=thread.id)
        except HTTPException:
            continue
        if str(snapshot.get("card_id") or "") == str(card_id):
            return thread
    return None


def _find_home_inline_thread(db: Session, *, parent_thread_id) -> Thread | None:
    candidates = db.scalars(
        select(Thread)
        .where(and_(Thread.parent_thread_id == parent_thread_id, Thread.kind == "inline"))
        .order_by(Thread.created_at.asc())
    ).all()
    for thread in candidates:
        try:
            snapshot = _get_system_snapshot(db, thread_id=thread.id)
        except HTTPException:
            continue
        if str(snapshot.get("source") or "") == "home":
            return thread
    return None
