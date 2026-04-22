from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.config import AGENT_ROOT, settings
from app.db.session import SessionLocal
from app.models import IdempotencyKey, LearningActivity, Message, Thread, ThreadEvent, WrongBookItem
from app.services import deepseek


PROMPT_VERSION = "1.0"
IDEMPOTENCY_ACTION = "inline_thread.post_user_message"
MAX_INLINE_INPUT_CHARS = 2000
FORCED_INLINE_ERROR_PARTIAL_TEXT = "这是已生成的部分回答。"

ASK_AGENT_ACTION = {
    "action_id": "ask_agent",
    "label": "问 Agent",
    "kind": "secondary",
    "handler": "server",
}

FOLLOWUP_ACTIONS = {
    "practice": [
        {"action_id": "view_analysis", "label": "看详细解析", "enabled": False, "reason": "即将上线"},
        {"action_id": "similar_practice", "label": "就这个知识点刷 3 题", "enabled": False, "reason": "即将上线"},
        {"action_id": "add_to_wrong_book", "label": "加入错题本", "enabled": False, "reason": "即将上线"},
        {"action_id": "copy_answer", "label": "复制回答", "enabled": True, "handler": "client"},
        {"action_id": "close_inline", "label": "返回题目", "enabled": True, "handler": "client"},
    ],
    "review": [
        {"action_id": "retry_question", "label": "再试一次", "enabled": False, "reason": "即将上线"},
        {"action_id": "mark_mastered", "label": "标记已掌握", "enabled": False, "reason": "即将上线"},
        {"action_id": "view_analysis", "label": "看详细解析", "enabled": False, "reason": "即将上线"},
        {"action_id": "copy_answer", "label": "复制回答", "enabled": True, "handler": "client"},
        {"action_id": "close_inline", "label": "返回题目", "enabled": True, "handler": "client"},
    ],
}


@dataclass(frozen=True)
class InlinePostResult:
    message_id: str
    thread_id: str


class _TextAccumulator:
    def __init__(self, *, min_chars: int, interval_ms: int) -> None:
        self.min_chars = max(int(min_chars or 1), 1)
        self.interval_seconds = max(float(interval_ms or 0) / 1000, 0)
        self.buffer: list[str] = []
        self.full_text_parts: list[str] = []
        self.last_flush_at = time.perf_counter()

    def feed(self, text_delta: str) -> str:
        text = str(text_delta or "")
        if not text:
            return ""
        self.buffer.append(text)
        self.full_text_parts.append(text)
        elapsed = time.perf_counter() - self.last_flush_at
        if sum(len(item) for item in self.buffer) >= self.min_chars or elapsed >= self.interval_seconds:
            return self.drain()
        return ""

    def drain(self) -> str:
        if not self.buffer:
            return ""
        text = "".join(self.buffer)
        self.buffer = []
        self.last_flush_at = time.perf_counter()
        return text

    def total_text(self) -> str:
        return "".join(self.full_text_parts)


def _now() -> datetime:
    return datetime.now(UTC)


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _is_force_inline_stream_error() -> bool:
    value = settings.agent_force_inline_stream_error
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _truncate(value: str | None, max_chars: int) -> str:
    text = str(value or "")
    limit = max(int(max_chars or 0), 0)
    if limit <= 0 or len(text) <= limit:
        return text
    return f"{text[:limit]}…"


def _title_from_snapshot(snapshot: dict) -> str:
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
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "card_payload_invalid", "题卡内容不完整")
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
    payload = _extract_payload(card)
    question_uid = str(payload.get("question_uid") or "").strip()
    if not question_uid:
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "question_uid_required", "题目信息不完整")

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
        raise _error(status.HTTP_409_CONFLICT, "inline_context_missing", "追问上下文不存在")
    return row


def _get_system_snapshot(db: Session, *, thread_id) -> dict:
    row = _get_system_message(db, thread_id=thread_id)
    meta = row.meta if isinstance(row.meta, dict) else {}
    snapshot = meta.get("context_snapshot") if isinstance(meta.get("context_snapshot"), dict) else None
    if not snapshot:
        raise _error(status.HTTP_409_CONFLICT, "inline_context_missing", "追问上下文不存在")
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
                Thread.kind.in_(("practice", "review")),
            )
        )
        .with_for_update()
    )
    if parent is None:
        raise _error(status.HTTP_404_NOT_FOUND, "parent_thread_not_found", "父会话不存在")

    existing = _find_inline_thread_for_card(db, parent_thread_id=parent.id, card_id=card_id)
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


def _message_text(message: Message) -> str:
    texts: list[str] = []
    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "text":
            texts.append(str(part.get("text") or ""))
    return "".join(texts)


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
        raise _error(status.HTTP_400_BAD_REQUEST, "invalid_request", "content 形态不合法")
    texts: list[str] = []
    for part in content:
        if not isinstance(part, dict) or part.get("type") != "text":
            raise _error(status.HTTP_400_BAD_REQUEST, "invalid_request", "content 形态不合法")
        texts.append(str(part.get("text") or ""))
    text = "".join(texts).strip()
    if not text:
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "empty_content", "请输入问题")
    if len(text) > MAX_INLINE_INPUT_CHARS:
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "content_too_long", "问题最多 2000 字")
    return text


def write_user_message(db: Session, *, thread: Thread, text: str, context_snapshot: dict) -> Message:
    system_message = _get_system_message(db, thread_id=thread.id)
    has_prior_user_message = (
        db.scalar(
            select(Message.id)
            .where(and_(Message.thread_id == thread.id, Message.role == "user"))
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(1)
        )
        is not None
    )
    context_meta = (
        {"context_snapshot_ref": str(system_message.id)}
        if has_prior_user_message
        else {"context_snapshot": context_snapshot}
    )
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


def get_cached_inline_response(db: Session, *, user_id: int, key) -> dict | None:
    if key is None:
        return None
    cached = db.scalar(select(IdempotencyKey).where(IdempotencyKey.key == key).with_for_update())
    if cached is None:
        return None
    if int(cached.user_id) != int(user_id):
        raise _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "idempotency_key_user_mismatch", "幂等键不属于当前用户")
    expires_at = cached.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at > _now():
        return cached.response_json
    db.delete(cached)
    db.flush()
    return None


def cache_inline_response(db: Session, *, user_id: int, key, response: dict) -> None:
    if key is None:
        return
    db.add(
        IdempotencyKey(
            key=key,
            user_id=user_id,
            action=IDEMPOTENCY_ACTION,
            response_json=response,
            status_code=200,
            expires_at=_now() + timedelta(seconds=int(settings.idempotency_ttl_seconds)),
        )
    )


def _prompt_template_body() -> str:
    path = Path(AGENT_ROOT) / "app" / "prompts" / "concept_explain.md"
    raw = path.read_text(encoding="utf-8")
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            return parts[2].strip()
    return raw.strip()


def _options_compact(options: list[dict]) -> str:
    values = []
    for option in options:
        values.append(f"{option.get('key')}. {option.get('text')}")
    return "；".join(values) if values else "无"


def _render_system_prompt(snapshot: dict) -> str:
    correct_text = "正确" if bool(snapshot.get("is_correct")) else "错误"
    review_block = ""
    if snapshot.get("source") == "review":
        previous = snapshot.get("previous_answer_snapshot") if isinstance(snapshot.get("previous_answer_snapshot"), dict) else {}
        review_block = (
            f"\n- 这道题在错题本中：累计复习 {snapshot.get('review_count') or 0} 次，"
            f"连续答对 {snapshot.get('consecutive_correct') or 0} 次。\n"
            f"- 上次错在：{previous.get('selected') or '--'} 于 {previous.get('submitted_at') or '--'}。"
        )
    return _prompt_template_body().format(
        question_uid=snapshot.get("question_uid") or "",
        section=snapshot.get("section") or "",
        stem_truncated=snapshot.get("stem") or "",
        options_compact=_options_compact(snapshot.get("options") or []),
        correct_answer=snapshot.get("correct_answer") or "",
        user_answer=snapshot.get("user_answer") or "",
        correct_text=correct_text,
        point_ids=", ".join(snapshot.get("point_ids") or []) or "无",
        analysis_truncated=snapshot.get("analysis") or "无",
        review_block=review_block,
    ).strip()


def build_prompt_messages(*, context_snapshot: dict, history: list[Message]) -> list[dict]:
    prompt_messages = [{"role": "system", "content": _render_system_prompt(context_snapshot)}]
    window_size = max(int(settings.inline_max_turns_window), 1) * 2
    non_system = [message for message in history if message.role in {"user", "assistant"}]
    for message in non_system[-window_size:]:
        text = _message_text(message).strip()
        if not text:
            continue
        prompt_messages.append({"role": message.role, "content": text})
    return prompt_messages


def _load_prompt_inputs(db: Session, *, thread_id, user_id: int) -> tuple[dict, list[Message]]:
    thread = db.scalar(select(Thread).where(and_(Thread.id == thread_id, Thread.user_id == user_id)))
    if thread is None or thread.kind != "inline":
        raise _error(status.HTTP_404_NOT_FOUND, "thread_not_found", "会话不存在")
    snapshot = _get_system_snapshot(db, thread_id=thread.id)
    messages = db.scalars(
        select(Message)
        .where(and_(Message.thread_id == thread.id, Message.role.in_(("user", "assistant"))))
        .order_by(Message.created_at.asc(), Message.id.asc())
    ).all()
    return snapshot, messages


def _create_assistant_placeholder(*, thread_id, user_id: int, user_message_id) -> UUID:
    assistant_id = uuid4()
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(and_(Thread.id == thread_id, Thread.user_id == user_id)).with_for_update())
        if thread is None:
            raise _error(status.HTTP_404_NOT_FOUND, "thread_not_found", "会话不存在")
        message = Message(
            id=assistant_id,
            thread_id=thread.id,
            user_id=user_id,
            role="assistant",
            content=[],
            meta={
                "prompt_version": PROMPT_VERSION,
                "model": settings.deepseek_model,
                "context_snapshot_ref": str(user_message_id),
            },
        )
        db.add(message)
        db.flush()
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_id,
            event_name="message.start",
            payload={"message_id": str(assistant_id), "role": "assistant"},
        )
        db.commit()
    return assistant_id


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


def _emit_followup_actions(*, thread_id, assistant_message_id, source: str) -> None:
    actions = FOLLOWUP_ACTIONS.get(source) or FOLLOWUP_ACTIONS["practice"]
    _append_event(
        thread_id=thread_id,
        message_id=assistant_message_id,
        event_name="content.delta",
        payload={
            "message_id": str(assistant_message_id),
            "index": 1,
            "type": "followup_actions",
            "actions": actions,
        },
    )


def _finalize_assistant_success(
    *,
    thread_id,
    assistant_message_id,
    user_id: int,
    full_text: str,
    usage: dict,
    latency_ms: int,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        message.content = [{"type": "text", "text": full_text}]
        meta = message.meta if isinstance(message.meta, dict) else {}
        message.meta = {**meta, "token_usage": usage, "latency_ms": int(latency_ms)}
        db.add(
            LearningActivity(
                user_id=user_id,
                type="concept_explained",
                ref_type="concept_explanation",
                ref_id=str(assistant_message_id),
                duration_ms=int(latency_ms),
                alignment="unaligned",
                occurred_at=_now(),
            )
        )
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="message.end",
            payload={
                "message_id": str(assistant_message_id),
                "stop_reason": "complete",
                "token_usage": usage,
                "latency_ms": int(latency_ms),
            },
        )
        db.commit()


def _finalize_assistant_error(
    *,
    thread_id,
    assistant_message_id,
    full_text: str,
    code: str,
    message_text: str,
    stop_reason: str,
    retriable: bool,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        message.content = [{"type": "text", "text": full_text}]
        meta = message.meta if isinstance(message.meta, dict) else {}
        message.meta = {**meta, "error": {"code": code, "message": message_text}}
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="error",
            payload={"message_id": str(assistant_message_id), "code": code, "message": message_text, "retriable": retriable},
        )
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="message.end",
            payload={"message_id": str(assistant_message_id), "stop_reason": stop_reason},
        )
        db.commit()


async def run_inline_streaming_turn(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        context_snapshot, history = _load_prompt_inputs(db, thread_id=thread_id, user_id=user_id)
        prompt_messages = build_prompt_messages(context_snapshot=context_snapshot, history=history)

    assistant_message_id = _create_assistant_placeholder(
        thread_id=thread_id,
        user_id=user_id,
        user_message_id=user_message_id,
    )
    accumulator = _TextAccumulator(
        min_chars=int(settings.inline_stream_flush_min_chars),
        interval_ms=int(settings.inline_stream_flush_interval_ms),
    )
    started_at = time.perf_counter()
    usage = {"prompt": 0, "completion": 0}

    try:
        if _is_force_inline_stream_error():
            forced_text = FORCED_INLINE_ERROR_PARTIAL_TEXT
            accumulator.feed(forced_text)
            _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=accumulator.drain())
            raise deepseek.DeepSeekError("forced_inline_stream_error", "已强制模拟 inline 流式错误")

        async for chunk in deepseek.stream_chat_completion(
            messages=prompt_messages,
            timeout_seconds=int(settings.inline_llm_timeout_seconds),
            idle_timeout_seconds=int(settings.inline_llm_stream_idle_seconds),
        ):
            if chunk.usage is not None:
                usage = chunk.usage
            if chunk.text_delta:
                text_delta = accumulator.feed(chunk.text_delta)
                _flush_text_delta(
                    thread_id=thread_id,
                    assistant_message_id=assistant_message_id,
                    text_delta=text_delta,
                )

        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        full_text = accumulator.total_text()
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        _emit_followup_actions(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            source=str(context_snapshot.get("source") or "practice"),
        )
        _finalize_assistant_success(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            user_id=user_id,
            full_text=full_text,
            usage=usage,
            latency_ms=latency_ms,
        )
    except deepseek.DeepSeekError as exc:
        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        _finalize_assistant_error(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            full_text=accumulator.total_text(),
            code=exc.code,
            message_text=exc.message,
            stop_reason="idle_timeout" if exc.code == "idle_timeout" else "llm_error",
            retriable=exc.code in {"idle_timeout", "timeout", "http_error"},
        )
    except Exception:
        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        _finalize_assistant_error(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            full_text=accumulator.total_text(),
            code="server_error",
            message_text="回复生成失败，请稍后重试",
            stop_reason="llm_error",
            retriable=True,
        )
