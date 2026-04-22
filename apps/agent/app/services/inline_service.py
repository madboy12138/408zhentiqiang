from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import and_, select, text
from sqlalchemy.orm import Session

from app.core.config import AGENT_ROOT, settings
from app.db.session import SessionLocal
from app.models import IdempotencyKey, LearningActivity, Message, Thread, ThreadEvent, WrongBookItem
from app.services import deepseek
from app.services.home_context_service import build_home_context_snapshot
from app.services import turn_cancellation
from app.services.thread_events import append_card_update_event, patch_message_card
from app.services.tools import ToolContext, ToolContextState, ToolError, execute_tool, lookup, to_deepseek_tools


CONCEPT_PROMPT_PATH = Path(AGENT_ROOT) / "app" / "prompts" / "concept_explain.md"
HOME_ORCHESTRATOR_PROMPT_PATH = Path(AGENT_ROOT) / "app" / "prompts" / "home_orchestrator.md"


def _split_prompt_frontmatter(raw: str) -> tuple[dict, str]:
    if not raw.startswith("---"):
        return {}, raw.strip()
    parts = raw.split("---", 2)
    if len(parts) != 3:
        return {}, raw.strip()
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"')
    return meta, parts[2].strip()


def _prompt_version(path: Path, *, default: str = "1.0") -> str:
    meta, _body = _split_prompt_frontmatter(path.read_text(encoding="utf-8"))
    return str(meta.get("version") or default)


CONCEPT_EXPLAIN_PROMPT_VERSION = _prompt_version(CONCEPT_PROMPT_PATH)
HOME_ORCHESTRATOR_PROMPT_VERSION = _prompt_version(HOME_ORCHESTRATOR_PROMPT_PATH)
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
    "home": [
        {"action_id": "copy_answer", "label": "复制回答", "enabled": True, "handler": "client"},
        {"action_id": "close_inline", "label": "返回首页", "enabled": True, "handler": "client"},
    ],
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
    if source == "home":
        snapshot = build_home_context_snapshot(db, user_id=user_id)
        snapshot["parent_thread_id"] = str(parent_thread_id)
        snapshot["card_id"] = str(card_id)
        return snapshot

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
        raise _error(status.HTTP_404_NOT_FOUND, "parent_thread_not_found", "父会话不存在")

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
        raise _error(status.HTTP_404_NOT_FOUND, "parent_thread_not_found", "工作台会话不存在")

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
    _meta, body = _split_prompt_frontmatter(CONCEPT_PROMPT_PATH.read_text(encoding="utf-8"))
    return body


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


def _home_prompt_template_body() -> str:
    _meta, body = _split_prompt_frontmatter(HOME_ORCHESTRATOR_PROMPT_PATH.read_text(encoding="utf-8"))
    return body


def _json_compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _render_home_system_prompt(snapshot: dict) -> str:
    profile = snapshot.get("user_profile") if isinstance(snapshot.get("user_profile"), dict) else {}
    today_plan = snapshot.get("today_plan_summary") if isinstance(snapshot.get("today_plan_summary"), dict) else {}
    mastery = snapshot.get("mastery_top3_weak") if isinstance(snapshot.get("mastery_top3_weak"), list) else []
    exam_code = str(profile.get("exam_code") or "").strip()
    return _home_prompt_template_body().format(
        exam_code_label=exam_code or "未设置",
        streak_current=int(profile.get("streak_current") or 0),
        streak_longest=int(profile.get("streak_longest") or 0),
        today_plan_summary_json=_json_compact(today_plan),
        mastery_top3_weak_json=_json_compact(mastery),
    ).strip()


def build_orchestrated_prompt_messages(*, context_snapshot: dict, history: list[Message]) -> list[dict]:
    prompt_messages = [{"role": "system", "content": _render_home_system_prompt(context_snapshot)}]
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


def _create_assistant_placeholder(*, thread_id, user_id: int, user_message_id, prompt_meta: dict) -> UUID:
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
                **prompt_meta,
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
    stop_reason: str = "complete",
    write_learning_activity: bool = True,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        existing_cards = [
            part
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "card"
        ]
        message.content = [{"type": "text", "text": full_text}, *existing_cards]
        meta = message.meta if isinstance(message.meta, dict) else {}
        message.meta = {**meta, "token_usage": usage, "latency_ms": int(latency_ms)}
        if write_learning_activity:
            db.add(
                LearningActivity(
                    user_id=user_id,
                    type="concept_explained",
                    ref_type="concept_explanation",
                    ref_id=str(assistant_message_id),
                    duration_ms=int(latency_ms),
                    alignment="ad_hoc_far",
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
                "stop_reason": stop_reason,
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
    tool_rounds: list[dict] | None = None,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        existing_cards = [
            part
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "card"
        ]
        message.content = [{"type": "text", "text": full_text}, *existing_cards]
        meta = message.meta if isinstance(message.meta, dict) else {}
        message.meta = {
            **meta,
            "error": {"code": code, "message": message_text},
            **({"tool_rounds": tool_rounds} if tool_rounds is not None else {}),
        }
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


def _usage_add(total: dict, usage: dict | None) -> None:
    if not isinstance(usage, dict):
        return
    total["prompt"] = int(total.get("prompt") or 0) + int(usage.get("prompt") or 0)
    total["completion"] = int(total.get("completion") or 0) + int(usage.get("completion") or 0)


def _parse_tool_arguments(raw_arguments: str) -> tuple[dict, str | None]:
    raw = str(raw_arguments or "").strip()
    if not raw:
        return {}, None
    if len(raw) > int(settings.tool_arguments_max_chars):
        return {}, "arguments_too_large"
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}, "invalid_arguments_json"
    if not isinstance(value, dict):
        return {}, "invalid_arguments"
    return {key: value for key, value in value.items() if key != "user_id"}, None


def _truncate_tool_result(result: dict) -> dict:
    limit = int(settings.tool_result_max_chars)
    encoded = _json_compact(result)
    if limit <= 0 or len(encoded) <= limit:
        return result
    return {"truncated": True, "raw_json_prefix": encoded[:limit]}


def _tool_call_for_prompt(*, tool_call_id: str, name: str, arguments: dict) -> dict:
    return {
        "id": tool_call_id,
        "type": "function",
        "function": {
            "name": name,
            "arguments": _json_compact(arguments),
        },
    }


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


def _apply_tool_statement_timeout(db: Session, *, enabled: bool) -> None:
    if not enabled:
        return
    bind = db.get_bind()
    if bind.dialect.name == "sqlite":
        return
    timeout_ms = max(int(settings.tool_db_statement_timeout_ms), 1)
    db.execute(text("SELECT set_config('statement_timeout', :ms, true)").bindparams(ms=str(timeout_ms)))


def _emit_card_part_event(*, thread_id, assistant_message_id, card: dict) -> None:
    card_payload = card if isinstance(card, dict) else {}
    if not card_payload.get("card_id"):
        card_payload["card_id"] = str(uuid4())
    card_payload["type"] = "card"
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


def _run_tool_executor(
    *,
    name: str,
    caller_user_id: int,
    arguments: dict,
    emit_card_part=None,
    emit_card_patch=None,
    tool_context: ToolContext | None = None,
) -> dict:
    with SessionLocal() as db:
        spec = lookup(name)
        _apply_tool_statement_timeout(db, enabled=bool(spec and spec.is_side_effect))
        try:
            result = execute_tool(
                db,
                name=name,
                caller_user_id=caller_user_id,
                arguments=arguments,
                emit_card_part=emit_card_part,
                emit_card_patch=emit_card_patch,
                tool_context=tool_context,
            )
            db.commit()
            return result
        except Exception:
            db.rollback()
            raise


async def _execute_tool_call(
    *,
    thread_id,
    assistant_message_id,
    user_message_id,
    caller_user_id: int,
    round_num: int,
    raw_tool_call: dict,
    raw_user_text: str,
    tool_context_state: ToolContextState,
) -> tuple[dict, dict]:
    tool_call_id = str(raw_tool_call.get("id") or f"call_{uuid4().hex}")
    name = str(raw_tool_call.get("name") or "").strip()
    raw_arguments = str(raw_tool_call.get("arguments") or "")
    arguments, parse_error = _parse_tool_arguments(raw_arguments)
    spec = lookup(name) if name else None
    _emit_tool_call_event(
        thread_id=thread_id,
        assistant_message_id=assistant_message_id,
        tool_call_id=tool_call_id,
        name=name,
        arguments=arguments,
        round_num=round_num,
    )

    started_at = time.perf_counter()
    result = None
    error = None
    tool_context = None
    if not name or spec is None:
        error = {"code": "unknown_tool", "message": "未知工具"}
    elif parse_error == "arguments_too_large":
        error = {"code": "arguments_too_large", "message": "工具参数过长"}
    elif parse_error == "invalid_arguments_json":
        error = {"code": "invalid_arguments_json", "message": "工具参数不是合法 JSON"}
    elif parse_error is not None:
        error = {"code": "invalid_arguments", "message": "工具参数不是合法 JSON object"}
    else:
        tool_context = ToolContext(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            user_message_id=user_message_id,
            user_id=caller_user_id,
            round_num=round_num,
            raw_user_text=raw_user_text,
            state=tool_context_state,
        )

        def emit_card_part(card: dict) -> None:
            _emit_card_part_event(
                thread_id=thread_id,
                assistant_message_id=assistant_message_id,
                card=card,
            )

        def emit_card_patch(card_id: str, patch: dict) -> bool:
            return _emit_card_patch_event(
                assistant_message_id=assistant_message_id,
                card_id=card_id,
                patch=patch,
            )

        try:
            timeout_seconds = float(spec.timeout_seconds or settings.tool_execution_timeout_seconds)
            result = await asyncio.wait_for(
                asyncio.to_thread(
                    _run_tool_executor,
                    name=name,
                    caller_user_id=caller_user_id,
                    arguments=arguments,
                    emit_card_part=emit_card_part,
                    emit_card_patch=emit_card_patch,
                    tool_context=tool_context,
                ),
                timeout=timeout_seconds,
            )
            result = _truncate_tool_result(result if isinstance(result, dict) else {"value": result})
            if name == "classify_ad_hoc_intent" and isinstance(result, dict):
                tool_context_state.last_intent_type = str(result.get("intent_type") or "")
                try:
                    tool_context_state.last_intent_confidence = float(result.get("confidence"))
                except (TypeError, ValueError):
                    tool_context_state.last_intent_confidence = None
                raw_point_ids = result.get("point_ids") if isinstance(result.get("point_ids"), list) else []
                tool_context_state.last_intent_point_ids = [str(item) for item in raw_point_ids]
                tool_context_state.last_out_of_scope = bool(result.get("out_of_scope"))
        except asyncio.TimeoutError:
            error = {"code": "tool_timeout", "message": "工具执行超时"}
        except ValidationError as exc:
            first = exc.errors()[0] if exc.errors() else {}
            error = {"code": "invalid_arguments", "message": str(first.get("msg") or "参数校验失败")}
        except ToolError as exc:
            error = {"code": exc.code, "message": exc.message}
        except Exception as exc:
            error = {"code": "tool_failed", "message": str(exc) or "工具执行失败"}

    duration_ms = int((time.perf_counter() - started_at) * 1000)
    _emit_tool_result_event(
        thread_id=thread_id,
        assistant_message_id=assistant_message_id,
        tool_call_id=tool_call_id,
        result=result,
        error=error,
        duration_ms=duration_ms,
    )
    summary = {
        "round": int(round_num),
        "tool_call_id": tool_call_id,
        "name": name,
        "duration_ms": duration_ms,
        "status": "error" if error else "ok",
        "side_effects": tool_context.consume_side_effects() if tool_context is not None else [],
    }
    if error:
        summary["error_code"] = error["code"]
    tool_result = {
        "tool_call_id": tool_call_id,
        "name": name,
        "arguments": arguments,
        "result": result,
        "error": error,
        "duration_ms": duration_ms,
    }
    return tool_result, summary


def _finalize_orchestrated_assistant(
    *,
    thread_id,
    assistant_message_id,
    full_text: str,
    usage: dict,
    latency_ms: int,
    tool_rounds: list[dict],
    stop_reason: str,
) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == thread_id).with_for_update())
        message = db.scalar(select(Message).where(Message.id == assistant_message_id).with_for_update())
        if thread is None or message is None:
            return
        existing_cards = [
            part
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "card"
        ]
        message.content = [{"type": "text", "text": full_text}, *existing_cards]
        meta = message.meta if isinstance(message.meta, dict) else {}
        message.meta = {
            **meta,
            "token_usage": usage,
            "latency_ms": int(latency_ms),
            "tool_rounds": tool_rounds,
        }
        _append_event_to_thread(
            db,
            thread=thread,
            message_id=assistant_message_id,
            event_name="message.end",
            payload={
                "message_id": str(assistant_message_id),
                "stop_reason": stop_reason,
                "token_usage": usage,
                "latency_ms": int(latency_ms),
            },
        )
        db.commit()


async def run_orchestrated_turn(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        context_snapshot, history = _load_prompt_inputs(db, thread_id=thread_id, user_id=user_id)
        prompt_messages = build_orchestrated_prompt_messages(context_snapshot=context_snapshot, history=history)
        user_message = db.get(Message, UUID(str(user_message_id)))
        raw_user_text = _message_text(user_message) if user_message is not None else ""

    assistant_message_id = _create_assistant_placeholder(
        thread_id=thread_id,
        user_id=user_id,
        user_message_id=user_message_id,
        prompt_meta={
            "prompt_version": HOME_ORCHESTRATOR_PROMPT_VERSION,
            "home_orchestrator_version": HOME_ORCHESTRATOR_PROMPT_VERSION,
        },
    )
    accumulator = _TextAccumulator(
        min_chars=int(settings.inline_stream_flush_min_chars),
        interval_ms=int(settings.inline_stream_flush_interval_ms),
    )
    started_at = time.perf_counter()
    usage = {"prompt": 0, "completion": 0}
    tool_rounds: list[dict] = []
    tool_context_state = ToolContextState()
    stop_reason = "complete"
    cancel_event = turn_cancellation.register(thread_id)

    try:
        max_rounds = max(int(settings.tool_calling_max_rounds), 0)
        for round_num in range(1, max_rounds + 2):
            if cancel_event.is_set():
                stop_reason = "user_cancelled"
                break
            is_force_text_round = round_num == max_rounds + 1
            assembler = deepseek.ToolCallAssembler()
            finish_reason = None
            round_text_parts: list[str] = []
            async for chunk in deepseek.stream_chat_completion(
                messages=prompt_messages,
                timeout_seconds=int(settings.inline_llm_timeout_seconds),
                idle_timeout_seconds=int(settings.inline_llm_stream_idle_seconds),
                tools=None if is_force_text_round else to_deepseek_tools(),
                tool_choice="none" if is_force_text_round else None,
            ):
                if cancel_event.is_set():
                    stop_reason = "user_cancelled"
                    break
                _usage_add(usage, chunk.usage)
                if chunk.tool_call_delta is not None:
                    assembler.feed(chunk.tool_call_delta)
                if chunk.text_delta:
                    if is_force_text_round:
                        text_delta = accumulator.feed(chunk.text_delta)
                        _flush_text_delta(
                            thread_id=thread_id,
                            assistant_message_id=assistant_message_id,
                            text_delta=text_delta,
                        )
                    else:
                        round_text_parts.append(chunk.text_delta)
                if chunk.finish_reason:
                    finish_reason = chunk.finish_reason
            if stop_reason == "user_cancelled":
                break

            tool_calls = assembler.finalize()
            if finish_reason == "tool_calls" and tool_calls:
                if is_force_text_round:
                    stop_reason = "tool_rounds_exceeded"
                    break

                prompt_tool_calls = []
                tool_results = []
                for tool_call in tool_calls:
                    if cancel_event.is_set():
                        stop_reason = "user_cancelled"
                        break
                    tool_result, summary = await _execute_tool_call(
                        thread_id=thread_id,
                        assistant_message_id=assistant_message_id,
                        user_message_id=user_message_id,
                        caller_user_id=user_id,
                        round_num=round_num,
                        raw_tool_call=tool_call,
                        raw_user_text=raw_user_text,
                        tool_context_state=tool_context_state,
                    )
                    tool_rounds.append(summary)
                    prompt_tool_calls.append(
                        _tool_call_for_prompt(
                            tool_call_id=tool_result["tool_call_id"],
                            name=tool_result["name"],
                            arguments=tool_result["arguments"],
                        )
                    )
                    tool_results.append(tool_result)
                if stop_reason == "user_cancelled":
                    break

                prompt_messages.append({"role": "assistant", "content": "", "tool_calls": prompt_tool_calls})
                for tool_result in tool_results:
                    prompt_messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_result["tool_call_id"],
                            "content": _json_compact(
                                {
                                    "result": tool_result["result"],
                                    "error": tool_result["error"],
                                    "duration_ms": tool_result["duration_ms"],
                                }
                            ),
                        }
                    )
                continue
            if round_text_parts:
                text_delta = accumulator.feed("".join(round_text_parts))
                _flush_text_delta(
                    thread_id=thread_id,
                    assistant_message_id=assistant_message_id,
                    text_delta=text_delta,
                )
            tail = accumulator.drain()
            _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
            break

        full_text = accumulator.total_text()
        if stop_reason == "tool_rounds_exceeded" and not full_text.strip():
            fallback = "我调用了多次工具仍未得出明确答案，你可以换个问法再试一次"
            accumulator.feed(fallback)
            _flush_text_delta(
                thread_id=thread_id,
                assistant_message_id=assistant_message_id,
                text_delta=accumulator.drain(),
            )
            full_text = accumulator.total_text()
        if stop_reason == "user_cancelled":
            tail = accumulator.drain()
            _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
            full_text = accumulator.total_text()
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        if stop_reason != "user_cancelled":
            _emit_followup_actions(thread_id=thread_id, assistant_message_id=assistant_message_id, source="home")
        _finalize_orchestrated_assistant(
            thread_id=thread_id,
            assistant_message_id=assistant_message_id,
            full_text=full_text,
            usage=usage,
            latency_ms=latency_ms,
            tool_rounds=tool_rounds,
            stop_reason=stop_reason,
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
            tool_rounds=tool_rounds,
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
            tool_rounds=tool_rounds,
        )
    finally:
        turn_cancellation.unregister(thread_id)


async def run_inline_streaming_turn(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        context_snapshot, history = _load_prompt_inputs(db, thread_id=thread_id, user_id=user_id)
        prompt_messages = build_prompt_messages(context_snapshot=context_snapshot, history=history)

    assistant_message_id = _create_assistant_placeholder(
        thread_id=thread_id,
        user_id=user_id,
        user_message_id=user_message_id,
        prompt_meta={
            "prompt_version": CONCEPT_EXPLAIN_PROMPT_VERSION,
            "inline_prompt_version": CONCEPT_EXPLAIN_PROMPT_VERSION,
        },
    )
    accumulator = _TextAccumulator(
        min_chars=int(settings.inline_stream_flush_min_chars),
        interval_ms=int(settings.inline_stream_flush_interval_ms),
    )
    started_at = time.perf_counter()
    usage = {"prompt": 0, "completion": 0}
    stop_reason = "complete"
    cancel_event = turn_cancellation.register(thread_id)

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
            if cancel_event.is_set():
                stop_reason = "user_cancelled"
                break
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
        if stop_reason != "user_cancelled":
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
            stop_reason=stop_reason,
            write_learning_activity=stop_reason != "user_cancelled",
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
    finally:
        turn_cancellation.unregister(thread_id)
