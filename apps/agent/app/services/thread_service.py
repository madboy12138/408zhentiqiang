from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from collections.abc import Callable
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.core.errors import api_error
from app.core.ids import coerce_uuid
from app.models import Message, PlanTask, PracticeSession, SelfAssessment, Thread, ThreadEvent
from app.services.diagnostic_service import build_diagnostic_card
from app.services.greeting_service import record_daily_home_visit
from app.services.onboarding_service import derive_onboarding_stage
from app.services.plan_service import load_latest_plan_card
from app.services.practice_service import (
    build_next_practice_question_card,
    create_practice_session_for_thread,
    get_practice_session_for_thread,
)
from app.services.review_service import (
    build_next_review_question_card,
    create_or_get_review_thread,
    find_in_progress_review_thread,
    get_review_session_for_thread,
    maybe_sync_wrong_book_card_on_home,
)
from app.services.retrospective_service import try_build_daily_retrospective
from app.services.thread_events import build_chips_part


WELCOME_TEXT = "欢迎使用 408 备考 Agent。先用 30 秒做个自评，让我了解你的基础。"

ONBOARDING_TARGET_SUGGESTIONS = [
    {"id": "target_kaoyan_408", "label": "考研 408", "value": "我要准备 2026 考研，计算机方向，考 408"},
    {"id": "target_ielts_toefl", "label": "雅思/托福", "value": "我要准备雅思/托福"},
    {"id": "target_civil_service", "label": "公务员考试", "value": "我要准备公务员考试"},
    {"id": "target_gaokao", "label": "高考", "value": "我要准备高考"},
    {"id": "target_cpa_law", "label": "法考/注会", "value": "我要准备法考或注会"},
    {"id": "target_other", "label": "其他", "value": "我有其他学习目标"},
]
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


def _create_or_get_home_thread(db: Session, *, user_id: int) -> Thread:
    existing = db.scalar(select(Thread).where(Thread.user_id == user_id, Thread.kind == "home"))
    if existing:
        return existing

    thread = Thread(user_id=user_id, kind="home", parent_thread_id=None, title=None)
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread


def _load_practice_parent(db: Session, *, user_id: int, parent_thread_id) -> Thread:
    if parent_thread_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "parent_thread_required", "message": "practice thread 必须指定 parent_thread_id"},
        )
    parent_id = coerce_uuid(parent_thread_id, code="parent_thread_invalid", message="parent_thread_id 无效")
    parent = db.scalar(
        select(Thread).where(Thread.id == parent_id, Thread.user_id == user_id, Thread.kind == "home")
    )
    if parent is None:
        raise _not_found()
    return parent


def _load_practice_plan_task(db: Session, *, user_id: int, ref: dict | None) -> PlanTask:
    plan_task_id = (ref or {}).get("plan_task_id") if isinstance(ref, dict) else None
    if plan_task_id is None:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "plan_task_required", "practice thread 必须指定 plan_task_id")
    task_id = coerce_uuid(plan_task_id, code="plan_task_invalid", message="plan_task_id 无效")
    task = db.scalar(select(PlanTask).where(PlanTask.id == task_id).with_for_update())
    if task is None or int(task.user_id) != int(user_id):
        raise api_error(status.HTTP_404_NOT_FOUND, "plan_task_not_found", "计划任务不存在或不属于当前用户")
    if task.task_type != "practice" or task.completed_at is not None or task.skipped_at is not None:
        raise api_error(status.HTTP_409_CONFLICT, "plan_task_invalid", "计划任务当前不可练习")
    return task


def _find_in_progress_practice_thread(db: Session, *, user_id: int, plan_task_id) -> Thread | None:
    session = db.scalar(
        select(PracticeSession)
        .where(
            and_(
                PracticeSession.user_id == user_id,
                PracticeSession.plan_task_id == plan_task_id,
                PracticeSession.status == "in_progress",
            )
        )
        .with_for_update()
    )
    if session is None:
        return None
    return db.scalar(select(Thread).where(Thread.id == session.thread_id, Thread.user_id == user_id))


def _create_or_get_practice_thread(
    db: Session,
    *,
    user_id: int,
    parent_thread_id,
    ref: dict | None,
) -> Thread:
    parent = _load_practice_parent(db, user_id=user_id, parent_thread_id=parent_thread_id)
    plan_task = _load_practice_plan_task(db, user_id=user_id, ref=ref)
    existing = _find_in_progress_practice_thread(db, user_id=user_id, plan_task_id=plan_task.id)
    if existing is not None:
        return existing

    thread = Thread(user_id=user_id, kind="practice", parent_thread_id=parent.id, title=plan_task.title)
    db.add(thread)
    db.flush()
    create_practice_session_for_thread(db, user_id=user_id, thread=thread, plan_task=plan_task)
    db.commit()
    db.refresh(thread)
    return thread


def _create_or_get_review_thread(
    db: Session,
    *,
    user_id: int,
    parent_thread_id,
    ref: dict | None,
) -> Thread:
    plan_task_id = (ref or {}).get("plan_task_id") if isinstance(ref, dict) else None
    thread = create_or_get_review_thread(
        db,
        user_id=user_id,
        parent_thread_id=parent_thread_id,
        plan_task_id=plan_task_id,
    )
    db.commit()
    db.refresh(thread)
    return thread


def create_or_get_thread(
    db: Session,
    *,
    user_id: int,
    kind: str,
    client: str | None = None,
    parent_thread_id=None,
    ref: dict | None = None,
) -> Thread:
    if kind not in {"home", "practice", "review"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "unsupported_thread_kind", "message": "不支持的 thread kind"},
        )

    try:
        if kind == "home":
            return _create_or_get_home_thread(db, user_id=user_id)
        if kind == "practice":
            return _create_or_get_practice_thread(
                db,
                user_id=user_id,
                parent_thread_id=parent_thread_id,
                ref=ref,
            )
        return _create_or_get_review_thread(
            db,
            user_id=user_id,
            parent_thread_id=parent_thread_id,
            ref=ref,
        )
    except IntegrityError:
        db.rollback()
        if kind == "home":
            existing = db.scalar(select(Thread).where(Thread.user_id == user_id, Thread.kind == "home"))
            if existing:
                return existing
            raise
        existing = None
        if kind == "practice":
            plan_task_id = (ref or {}).get("plan_task_id") if isinstance(ref, dict) else None
            if plan_task_id is not None:
                existing = _find_in_progress_practice_thread(
                    db,
                    user_id=user_id,
                    plan_task_id=coerce_uuid(plan_task_id, code="plan_task_invalid", message="plan_task_id 无效"),
                )
        elif kind == "review":
            existing = find_in_progress_review_thread(db, user_id=user_id)
        if existing:
            return existing
        raise
    except Exception:
        db.rollback()
        raise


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
        part_type = part.get("type")
        if part_type == "card":
            events.append(("content.delta", {"index": index, "type": "card", "card": part}))
        elif part_type == "chips":
            events.append(("content.delta", {"index": index, "type": "chips", "chips": part}))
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


def ensure_initial_home_messages(
    db: Session,
    *,
    thread: Thread,
    post_commit_callbacks: list[Callable[[], None]] | None = None,
) -> list[StreamEvent]:
    if thread.kind != "home":
        return []

    user_id = int(thread.user_id)
    stage = derive_onboarding_stage(db, user_id=user_id)

    if stage.name == "completed":
        # v2.3 附录 B.9: greeting / home_ask_agent_card 已转为非卡片 UI 组件（首页 Header / 底部 composer），
        # 这里不再向 home thread 追加；维持 daily_retrospective 与 wrong_book_card 的派生流程，
        # streak 副作用脱钩 greeting card，单独由 record_daily_home_visit 维护，供首页 Header 读取。
        events: list[StreamEvent] = []
        record_daily_home_visit(db, user_id=user_id)
        retrospective = try_build_daily_retrospective(db, user_id=user_id)
        if retrospective is not None:
            events.extend(_emit_assistant_message(db, thread=thread, content=[retrospective.card]))
            if post_commit_callbacks is not None:
                post_commit_callbacks.append(retrospective.post_commit)
        maybe_sync_wrong_book_card_on_home(db, user_id=user_id, apply_existing_patch=True)
        return events

    if int(thread.last_event_seq or 0) > 0:
        return []

    # v2.3 附录 B.9.2: onboarding_welcome 已转为 OnboardingFlowStep（流程页），
    # 不再当作 thread 内卡片 emit；保留 WELCOME_TEXT 作为首条引导文本。
    # v2.6 Scenario C 骨架：同一条消息内挂 chips，向 Scenario C 的对话式 onboarding 过渡。
    events: list[StreamEvent] = []
    greeting_content: list[dict] = [{"type": "text", "text": WELCOME_TEXT}]
    if stage.name == "self_assessment":
        greeting_content.append(
            build_chips_part(ONBOARDING_TARGET_SUGGESTIONS, chip_set_id="onboarding_target")
        )
    events.extend(_emit_assistant_message(db, thread=thread, content=greeting_content))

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


def ensure_initial_practice_thread_messages(db: Session, *, thread: Thread) -> list[StreamEvent]:
    if thread.kind != "practice":
        return []
    if int(thread.last_event_seq or 0) > 0:
        return []
    session = get_practice_session_for_thread(db, thread_id=thread.id, user_id=int(thread.user_id))
    card = build_next_practice_question_card(db, session=session)
    if card is None:
        return []
    return _emit_assistant_message(db, thread=thread, content=[card])


def ensure_initial_review_thread_messages(db: Session, *, thread: Thread) -> list[StreamEvent]:
    if thread.kind != "review":
        return []
    if int(thread.last_event_seq or 0) > 0:
        return []
    session = get_review_session_for_thread(db, thread_id=thread.id, user_id=int(thread.user_id))
    card = build_next_review_question_card(db, session=session)
    if card is None:
        return []
    return _emit_assistant_message(db, thread=thread, content=[card])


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
    role_by_message_id = load_message_roles_for_events(db, rows)
    return [
        StreamEvent(seq=row.seq, event_name=row.event_name, payload=hydrate_thread_event_payload(row, role_by_message_id))
        for row in rows
    ]


def _event_needs_role_hydration(row: ThreadEvent) -> bool:
    if row.event_name != "message.start" or row.message_id is None:
        return False
    payload = row.payload if isinstance(row.payload, dict) else {}
    return not str(payload.get("role") or "").strip()


def load_message_roles_for_events(db: Session, rows: list[ThreadEvent]) -> dict:
    message_ids = {row.message_id for row in rows if _event_needs_role_hydration(row)}
    if not message_ids:
        return {}
    result = db.execute(select(Message.id, Message.role).where(Message.id.in_(message_ids)))
    return {message_id: role for message_id, role in result}


def hydrate_thread_event_payload(row: ThreadEvent, role_by_message_id: dict | None = None) -> dict:
    payload = dict(row.payload or {}) if isinstance(row.payload, dict) else {}
    if _event_needs_role_hydration(row):
        role = (role_by_message_id or {}).get(row.message_id)
        if role:
            payload["role"] = role
    return payload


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
    post_commit_callbacks: list[Callable[[], None]] = []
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
            if thread.kind == "home":
                ensure_initial_home_messages(db, thread=thread, post_commit_callbacks=post_commit_callbacks)
            elif thread.kind == "practice":
                ensure_initial_practice_thread_messages(db, thread=thread)
            elif thread.kind == "review":
                ensure_initial_review_thread_messages(db, thread=thread)
            elif thread.kind == "inline":
                pass
        events = collect_stream_events(db, thread=thread, last_event_id=last_event_id)
        db.commit()
        for callback in post_commit_callbacks:
            callback()
        return events
    except Exception:
        db.rollback()
        raise
