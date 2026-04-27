from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, Callable
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.cards.plan_card import PLAN_CARD_DEFAULT_CONFIDENCE, PLAN_CARD_DEFAULT_MODE, PLAN_CARD_DEFAULT_SCOPE
from app.cards.wrong_book_card import WRONG_BOOK_CARD_TYPE
from app.core.config import AGENT_GENERATOR_TASK, llm_task_model, settings
from app.db.session import SessionLocal
from app.generators.retrospective import RetrospectiveInput
from app.models import (
    DailyRetrospective,
    PlanGeneration,
    PlanTask,
    Question,
    StudyPlan,
    Thread,
    UserKnowledgeState,
    UserProfile,
    WrongBookItem,
)
from app.orchestrator.graph import build_agent_graph
from app.proactive.engine import ProactiveEngine
from app.services.plan import compute_plan_confidence, is_first_plan_for_user, submit_plan_generation
from app.services.retrospective_service import aggregate_previous_day_evidence
from app.services.review_selection import (
    count_due_review_items,
    count_open_review_items,
    review_interval_days,
)
from app.services.thread_events import emit_assistant_message, find_latest_card_by_type


LOGGER = logging.getLogger(__name__)


GraphFactory = Callable[[], Any]


@dataclass(frozen=True)
class JobResult:
    scanned_users: int = 0
    triggered_users: int = 0
    skipped_users: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "scanned_users": self.scanned_users,
            "triggered_users": self.triggered_users,
            "skipped_users": self.skipped_users,
            "errors": self.errors,
            "details": self.details,
        }


def scheduler_now() -> datetime:
    return datetime.now(ZoneInfo(str(settings.scheduler_timezone or "Asia/Shanghai")))


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo(str(settings.scheduler_timezone or "Asia/Shanghai")))
    return value.astimezone(UTC)


def _session_factory(session_factory=None):
    return session_factory or SessionLocal


def _graph(graph_factory: GraphFactory | None = None):
    return (graph_factory or build_agent_graph)()


def _home_users(db: Session) -> list[tuple[int, str]]:
    rows = db.execute(
        select(UserProfile.user_id, Thread.id)
        .join(Thread, and_(Thread.user_id == UserProfile.user_id, Thread.kind == "home"))
        .where(UserProfile.onboarding_status == "completed")
        .order_by(UserProfile.user_id.asc())
    ).all()
    return [(int(user_id), str(thread_id)) for user_id, thread_id in rows]


def _pending_generation_exists(db: Session, *, user_id: int) -> bool:
    return bool(
        db.scalar(
            select(PlanGeneration.id)
            .where(and_(PlanGeneration.user_id == user_id, PlanGeneration.status == "pending"))
            .limit(1)
        )
    )


def _autopilot_users(db: Session) -> list[tuple[int, str]]:
    rows = db.execute(
        select(UserProfile.user_id, Thread.id)
        .join(Thread, and_(Thread.user_id == UserProfile.user_id, Thread.kind == "home"))
        .where(
            and_(
                UserProfile.onboarding_status == "completed",
                UserProfile.plan_autopilot_adopted_at.is_not(None),
            )
        )
        .order_by(UserProfile.user_id.asc())
    ).all()
    return [(int(user_id), str(thread_id)) for user_id, thread_id in rows]


def _week_bounds(today) -> tuple[Any, Any]:
    start = today - timedelta(days=today.weekday())
    return start, start + timedelta(days=6)


def _next_week_bounds(today) -> tuple[Any, Any]:
    start, _end = _week_bounds(today)
    next_start = start + timedelta(days=7)
    return next_start, next_start + timedelta(days=6)


def _next_week_plan_exists(db: Session, *, user_id: int, next_start, next_end) -> bool:
    return bool(
        db.scalar(
            select(StudyPlan.id)
            .where(
                and_(
                    StudyPlan.user_id == user_id,
                    StudyPlan.valid_from == next_start,
                    StudyPlan.valid_to == next_end,
                )
            )
            .limit(1)
        )
    )


def _mark_current_week_pending_rollovers(db: Session, *, user_id: int, today) -> list[str]:
    week_start, week_end = _week_bounds(today)
    active_plan = db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
        .order_by(StudyPlan.generated_at.desc())
        .with_for_update()
    )
    if active_plan is None:
        return []
    tasks = db.scalars(
        select(PlanTask)
        .where(
            and_(
                PlanTask.user_id == user_id,
                PlanTask.plan_id == active_plan.id,
                PlanTask.date >= week_start,
                PlanTask.date <= week_end,
                PlanTask.status.in_(["pending", "in_progress"]),
                PlanTask.completed_at.is_(None),
                PlanTask.skipped_at.is_(None),
            )
        )
        .order_by(PlanTask.date.asc(), PlanTask.sort_order.asc(), PlanTask.id.asc())
        .with_for_update()
    ).all()
    for task in tasks:
        task.status = "rolled_over"
    if tasks:
        db.flush()
    return [str(task.id) for task in tasks]


def _find_plan_card_id_by_generation(db: Session, *, user_id: int, generation_id: str) -> str | None:
    from app.models import Message

    messages = db.scalars(
        select(Message)
        .where(Message.user_id == user_id)
        .order_by(Message.created_at.desc())
    ).all()
    for message in messages:
        for part in reversed(message.content or []):
            if not isinstance(part, dict) or part.get("card_type") != "plan_card":
                continue
            payload = part.get("payload") if isinstance(part.get("payload"), dict) else {}
            if str(payload.get("generation_id") or "") == str(generation_id):
                return str(part.get("card_id") or "")
    return None


def _retry_meta(generation: PlanGeneration) -> dict[str, Any]:
    response_json = generation.response_json if isinstance(generation.response_json, dict) else {}
    retry = response_json.get("async_retry") if isinstance(response_json.get("async_retry"), dict) else {}
    return retry


def _retry_tier_for(age: timedelta, last_tier: int) -> int | None:
    schedule = ((timedelta(minutes=5), 1), (timedelta(minutes=30), 2), (timedelta(hours=2), 3))
    for delay, tier in schedule:
        if age >= delay and last_tier < tier:
            return tier
    return None


def _newer_candidate_plan_exists(db: Session, *, user_id: int, active_plan: StudyPlan) -> bool:
    return bool(
        db.scalar(
            select(StudyPlan.id)
            .where(
                and_(
                    StudyPlan.user_id == user_id,
                    StudyPlan.is_active.is_(False),
                    StudyPlan.generated_at >= active_plan.generated_at,
                )
            )
            .limit(1)
        )
    )


def _invoke_retrospective_card(
    *,
    user_id: int,
    thread_id: str,
    row: DailyRetrospective,
    graph_factory: GraphFactory | None,
) -> dict[str, Any]:
    data = RetrospectiveInput.from_record(row).model_dump(mode="json")
    data["kind"] = "card"
    return _graph(graph_factory).invoke(
        {
            "user_id": user_id,
            "thread_id": thread_id,
            "source": "scheduler",
            "event_type": "scheduler",
            "event": {
                "event_type": "scheduler",
                "trigger_type": "daily_retrospective_2230",
                "local_date": row.local_date.isoformat(),
            },
            "route": {"route_kind": "generate_card"},
            "target_card_type": "daily_retrospective",
            "generator_input": data,
        }
    )


def run_daily_retrospective_job(
    *,
    now: datetime | None = None,
    session_factory: sessionmaker | None = None,
    graph_factory: GraphFactory | None = None,
) -> JobResult:
    resolved_now = now or scheduler_now()
    today = resolved_now.date()
    local_date = today - timedelta(days=1)
    factory = _session_factory(session_factory)
    scanned = triggered = skipped = 0
    errors: list[dict[str, Any]] = []

    with factory() as db:
        users = _home_users(db)
    scanned = len(users)

    for user_id, thread_id in users:
        try:
            with factory() as db:
                existing = db.scalar(
                    select(DailyRetrospective)
                    .where(
                        and_(
                            DailyRetrospective.user_id == user_id,
                            DailyRetrospective.local_date == local_date,
                        )
                    )
                    .with_for_update()
                )
                if existing is not None:
                    skipped += 1
                    continue

                evidence = aggregate_previous_day_evidence(db, user_id=user_id, local_date=local_date)
                if int(evidence["activity_count"] or 0) <= 0:
                    skipped += 1
                    continue

                row = DailyRetrospective(
                    user_id=user_id,
                    local_date=local_date,
                    status="pending",
                    total_minutes=int(evidence["total_minutes"] or 0),
                    activity_count=int(evidence["activity_count"] or 0),
                    plan_completion_rate=float(evidence["plan_completion_rate"] or 0.0),
                    evidence_json=evidence["evidence_json"],
                    alignment_breakdown_json=evidence["alignment_breakdown_json"],
                    mastery_delta_json=evidence["mastery_delta_json"],
                    wrong_book_delta_json=evidence["wrong_book_delta_json"],
                    streak_snapshot_json=evidence["streak_snapshot_json"],
                    plan_tasks_snapshot_json=evidence["plan_tasks_snapshot_json"],
                )
                try:
                    with db.begin_nested():
                        db.add(row)
                        db.flush()
                except IntegrityError:
                    skipped += 1
                    db.rollback()
                    continue
                row_id = row.id
                db.commit()

            with factory() as db:
                row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.id == row_id))
                if row is None:
                    skipped += 1
                    continue
                _invoke_retrospective_card(
                    user_id=user_id,
                    thread_id=thread_id,
                    row=row,
                    graph_factory=graph_factory,
                )
            triggered += 1
        except Exception as exc:
            LOGGER.exception("daily_retrospective_job_user_failed user_id=%s", user_id)
            errors.append({"user_id": user_id, "error": type(exc).__name__, "message": str(exc)})

    return JobResult(scanned_users=scanned, triggered_users=triggered, skipped_users=skipped, errors=errors)


def _question_point_ids(question: Question | None) -> list[str]:
    if question is None:
        return []
    return [str(item) for item in (question.point_ids or []) if str(item or "").strip()]


def _has_mastery_skip(db: Session, *, user_id: int, question: Question | None) -> bool:
    point_ids = _question_point_ids(question)
    if not point_ids:
        return False
    score = db.scalar(
        select(func.max(UserKnowledgeState.mastery_score)).where(
            and_(UserKnowledgeState.user_id == user_id, UserKnowledgeState.point_id.in_(point_ids))
        )
    )
    if score is None:
        return False
    return Decimal(str(score)) >= Decimal(str(settings.review_mastery_skip_threshold))


def _due_items(db: Session, *, user_id: int, now_utc: datetime) -> list[tuple[WrongBookItem, Question | None]]:
    limit = max(1, int(settings.scheduler_wrong_book_batch_size or 200))
    rows = db.execute(
        select(WrongBookItem, Question)
        .join(Question, Question.question_uid == WrongBookItem.question_uid, isouter=True)
        .where(
            and_(
                WrongBookItem.user_id == user_id,
                WrongBookItem.mastered.is_(False),
                WrongBookItem.removed_at.is_(None),
                WrongBookItem.next_review_at.is_not(None),
                WrongBookItem.next_review_at <= now_utc,
            )
        )
        .order_by(WrongBookItem.next_review_at.asc(), WrongBookItem.id.asc())
        .limit(limit)
        .with_for_update()
    ).all()
    return [(item, question) for item, question in rows]


def _sync_wrong_book_card(
    db: Session,
    *,
    user_id: int,
    thread_id: str,
    now_utc: datetime,
    graph_factory: GraphFactory | None,
) -> bool:
    due = count_due_review_items(db, user_id=user_id, now=now_utc)
    open_total = count_open_review_items(db, user_id=user_id)
    existing = find_latest_card_by_type(db, user_id=user_id, card_type=WRONG_BOOK_CARD_TYPE)

    state: dict[str, Any] | None = None
    generator_input = {
        "kind": "card",
        "due_today_count": due,
        "total_open_count": open_total,
        "recent_added_count": 0,
    }
    if existing is None or (existing.card.get("state") == "dismissed" and open_total > 0):
        if open_total <= 0:
            return False
        state = {
            "user_id": user_id,
            "thread_id": thread_id,
            "source": "scheduler",
            "event_type": "scheduler",
            "event": {"event_type": "scheduler", "trigger_type": "wrong_book_due_0000"},
            "route": {"route_kind": "generate_card"},
            "target_card_type": "wrong_book_card",
            "generator_input": generator_input,
        }
    elif existing is not None:
        patch_input = {**generator_input, "kind": "patch"}
        state = {
            "user_id": user_id,
            "source": "scheduler",
            "event_type": "scheduler",
            "event": {"event_type": "scheduler", "trigger_type": "wrong_book_due_0000"},
            "route": {"route_kind": "update_existing_card"},
            "target_card_type": "wrong_book_card",
            "card_id": existing.card["card_id"],
            "current_card": existing.card,
            "generator_input": patch_input,
        }

    if state is None:
        return False
    db.commit()
    _graph(graph_factory).invoke(state)
    return True


def run_wrong_book_due_job(
    *,
    now: datetime | None = None,
    session_factory: sessionmaker | None = None,
    graph_factory: GraphFactory | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> JobResult:
    resolved_now = now or scheduler_now()
    resolved_now_utc = _utc(resolved_now)
    factory = _session_factory(session_factory)
    scanned = triggered = skipped = 0
    errors: list[dict[str, Any]] = []
    details = {"graduated": 0, "mastery_skipped": 0, "card_synced": 0}

    with factory() as db:
        users = _home_users(db)
    scanned = len(users)

    for user_id, thread_id in users:
        try:
            with factory() as db:
                due_items = _due_items(db, user_id=user_id, now_utc=resolved_now_utc)
                if not due_items:
                    skipped += 1
                    continue

                changed = False
                for item, question in due_items:
                    if item.manual_mastered or int(item.consecutive_correct or 0) >= int(settings.review_mastered_threshold):
                        item.mastered = True
                        item.next_review_at = None
                        item.updated_at = resolved_now_utc
                        details["graduated"] += 1
                        changed = True
                        continue
                    if _has_mastery_skip(db, user_id=user_id, question=question):
                        item.next_review_at = resolved_now_utc + timedelta(
                            days=review_interval_days(int(item.review_count or 0))
                        )
                        item.updated_at = resolved_now_utc
                        details["mastery_skipped"] += 1
                        changed = True

                if changed:
                    db.flush()
                card_synced = _sync_wrong_book_card(
                    db,
                    user_id=user_id,
                    thread_id=thread_id,
                    now_utc=resolved_now_utc,
                    graph_factory=graph_factory,
                )
                if card_synced:
                    details["card_synced"] += 1
                triggered += 1
        except Exception as exc:
            LOGGER.exception("wrong_book_due_job_user_failed user_id=%s", user_id)
            errors.append({"user_id": user_id, "error": type(exc).__name__, "message": str(exc)})
        sleep_seconds = float(settings.scheduler_wrong_book_sleep_seconds or 0)
        if sleep_seconds > 0:
            sleep_fn(sleep_seconds)

    return JobResult(scanned_users=scanned, triggered_users=triggered, skipped_users=skipped, errors=errors, details=details)


def run_plan_expiry_job(
    *,
    now: datetime | None = None,
    session_factory: sessionmaker | None = None,
    graph_factory: GraphFactory | None = None,
    submit_generation: Callable[..., None] = submit_plan_generation,
) -> JobResult:
    resolved_now = now or scheduler_now()
    today = resolved_now.date()
    factory = _session_factory(session_factory)
    scanned = triggered = skipped = 0
    errors: list[dict[str, Any]] = []

    with factory() as db:
        users = _home_users(db)
    scanned = len(users)

    for user_id, thread_id in users:
        try:
            generation_id: str | None = None
            confidence_level = PLAN_CARD_DEFAULT_CONFIDENCE
            is_first_plan = False
            with factory() as db:
                active_plan = db.scalar(
                    select(StudyPlan)
                    .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
                    .order_by(StudyPlan.generated_at.desc())
                    .with_for_update()
                )
                if active_plan is None or active_plan.valid_to >= today:
                    skipped += 1
                    continue
                if _pending_generation_exists(db, user_id=user_id) or _newer_candidate_plan_exists(
                    db,
                    user_id=user_id,
                    active_plan=active_plan,
                ):
                    skipped += 1
                    continue

                generation = PlanGeneration(
                    user_id=user_id,
                    diagnostic_test_id=None,
                    status="pending",
                    model=llm_task_model(AGENT_GENERATOR_TASK),
                    prompt_version=settings.llm_plan_prompt_version,
                    started_at=_utc(resolved_now),
                )
                db.add(generation)
                db.flush()
                generation_id = str(generation.id)
                confidence_level = compute_plan_confidence(db, user_id=user_id, diagnostic_test_id=None)
                is_first_plan = is_first_plan_for_user(db, user_id=user_id)
                db.commit()

            result = _graph(graph_factory).invoke(
                {
                    "user_id": user_id,
                    "thread_id": thread_id,
                    "source": "scheduler",
                    "event_type": "scheduler",
                    "event": {"event_type": "scheduler", "trigger_type": "plan_expiry_0010"},
                    "route": {"route_kind": "generate_card"},
                    "target_card_type": "plan_card",
                    "generator_input": {
                        "kind": "pending",
                        "generation_id": generation_id,
                        "diagnostic_test_id": None,
                        "mode": PLAN_CARD_DEFAULT_MODE,
                        "scope": PLAN_CARD_DEFAULT_SCOPE,
                        "confidence_level": confidence_level,
                        "rationale": "当前长期计划已到期，正在生成下一份计划。",
                        "is_first_plan": is_first_plan,
                    },
                }
            )
            card = result.get("card") if isinstance(result, dict) else None
            card_id = str(card.get("card_id") or "") if isinstance(card, dict) else ""
            if generation_id and card_id:
                submit_generation(
                    user_id=user_id,
                    card_id=card_id,
                    generation_id=generation_id,
                    diagnostic_test_id=None,
                )
            triggered += 1
        except Exception as exc:
            LOGGER.exception("plan_expiry_job_user_failed user_id=%s", user_id)
            errors.append({"user_id": user_id, "error": type(exc).__name__, "message": str(exc)})

    return JobResult(scanned_users=scanned, triggered_users=triggered, skipped_users=skipped, errors=errors)


def weekly_autopilot_generate(
    *,
    now: datetime | None = None,
    session_factory: sessionmaker | None = None,
    graph_factory: GraphFactory | None = None,
    submit_generation: Callable[..., None] = submit_plan_generation,
) -> JobResult:
    resolved_now = now or scheduler_now()
    today = resolved_now.date()
    next_start, next_end = _next_week_bounds(today)
    factory = _session_factory(session_factory)
    scanned = triggered = skipped = 0
    errors: list[dict[str, Any]] = []
    details = {"rollover_candidates": 0, "auto_active_candidates": 0}

    with factory() as db:
        users = _autopilot_users(db)
    scanned = len(users)

    for user_id, thread_id in users:
        try:
            generation_id: str | None = None
            rollover_task_ids: list[str] = []
            confidence_level = PLAN_CARD_DEFAULT_CONFIDENCE
            is_first_plan = False
            with factory() as db:
                if _pending_generation_exists(db, user_id=user_id) or _next_week_plan_exists(
                    db,
                    user_id=user_id,
                    next_start=next_start,
                    next_end=next_end,
                ):
                    skipped += 1
                    continue
                rollover_task_ids = _mark_current_week_pending_rollovers(db, user_id=user_id, today=today)
                generation = PlanGeneration(
                    user_id=user_id,
                    diagnostic_test_id=None,
                    status="pending",
                    model=llm_task_model(AGENT_GENERATOR_TASK),
                    prompt_version=settings.llm_plan_prompt_version,
                    started_at=_utc(resolved_now),
                    response_json={
                        "autopilot_scheduled": True,
                        "rollover_task_ids": rollover_task_ids,
                        "target_valid_from": next_start.isoformat(),
                        "target_valid_to": next_end.isoformat(),
                    },
                )
                db.add(generation)
                db.flush()
                generation_id = str(generation.id)
                confidence_level = compute_plan_confidence(db, user_id=user_id, diagnostic_test_id=None)
                is_first_plan = is_first_plan_for_user(db, user_id=user_id)
                db.commit()

            result = _graph(graph_factory).invoke(
                {
                    "user_id": user_id,
                    "thread_id": thread_id,
                    "source": "scheduler",
                    "event_type": "scheduler",
                    "event": {"event_type": "scheduler", "trigger_type": "weekly_autopilot_generate"},
                    "route": {"route_kind": "generate_card"},
                    "target_card_type": "plan_card",
                    "generator_input": {
                        "kind": "pending",
                        "generation_id": generation_id,
                        "diagnostic_test_id": None,
                        "mode": PLAN_CARD_DEFAULT_MODE,
                        "scope": PLAN_CARD_DEFAULT_SCOPE,
                        "confidence_level": confidence_level,
                        "rationale": "AI 正在生成下周计划。",
                        "is_first_plan": is_first_plan,
                    },
                }
            )
            card = result.get("card") if isinstance(result, dict) else None
            card_id = str(card.get("card_id") or "") if isinstance(card, dict) else ""
            if generation_id and card_id:
                submit_generation(
                    user_id=user_id,
                    card_id=card_id,
                    generation_id=generation_id,
                    diagnostic_test_id=None,
                )
            details["rollover_candidates"] += len(rollover_task_ids)
            details["auto_active_candidates"] += 1
            triggered += 1
        except Exception as exc:
            LOGGER.exception("weekly_autopilot_generate_user_failed user_id=%s", user_id)
            errors.append({"user_id": user_id, "error": type(exc).__name__, "message": str(exc)})

    return JobResult(scanned_users=scanned, triggered_users=triggered, skipped_users=skipped, errors=errors, details=details)


def async_retry_plan_generation(
    *,
    now: datetime | None = None,
    session_factory: sessionmaker | None = None,
    submit_generation: Callable[..., None] = submit_plan_generation,
) -> JobResult:
    resolved_now = _utc(now or scheduler_now())
    factory = _session_factory(session_factory)
    scanned = triggered = skipped = 0
    errors: list[dict[str, Any]] = []
    details = {"tier_1": 0, "tier_2": 0, "tier_3": 0, "failed_dialogs": 0}

    with factory() as db:
        generation_ids = [
            str(item)
            for item in db.scalars(
                select(PlanGeneration.id).where(PlanGeneration.status == "pending").order_by(PlanGeneration.created_at.asc())
            ).all()
        ]
    scanned = len(generation_ids)

    failure_text = (
        "AI 深度规划暂时不稳定,已经反复尝试 2 小时。你可以继续等,也可以让我先给你一份基础模板。"
    )

    for generation_id in generation_ids:
        try:
            with factory() as db:
                generation = db.scalar(
                    select(PlanGeneration)
                    .where(PlanGeneration.id == UUID(generation_id))
                    .with_for_update()
                )
                if generation is None or generation.status != "pending":
                    skipped += 1
                    continue
                started_at = generation.started_at or generation.created_at or resolved_now
                started_at_utc = _utc(started_at)
                age = resolved_now - started_at_utc
                retry = _retry_meta(generation)
                last_tier = int(retry.get("tier") or 0)
                response_json = generation.response_json if isinstance(generation.response_json, dict) else {}

                if age >= timedelta(hours=2) and last_tier >= 3:
                    generation.status = "failed"
                    generation.error_code = "async_retry_exhausted"
                    generation.error_message = "plan generation failed after async retries"
                    generation.completed_at = resolved_now
                    response_json["async_retry"] = {**retry, "failed_dialog_emitted_at": resolved_now.isoformat()}
                    generation.response_json = response_json
                    home = db.scalar(select(Thread).where(and_(Thread.user_id == generation.user_id, Thread.kind == "home")).limit(1))
                    if home is not None:
                        emit_assistant_message(db, thread=home, content=[{"type": "text", "text": failure_text}])
                    db.commit()
                    details["failed_dialogs"] += 1
                    triggered += 1
                    continue

                tier = _retry_tier_for(age, last_tier)
                if tier is None:
                    skipped += 1
                    continue
                card_id = _find_plan_card_id_by_generation(db, user_id=int(generation.user_id), generation_id=str(generation.id))
                if not card_id:
                    skipped += 1
                    continue
                submit_payload = {
                    "user_id": int(generation.user_id),
                    "card_id": card_id,
                    "generation_id": str(generation.id),
                    "diagnostic_test_id": str(generation.diagnostic_test_id) if generation.diagnostic_test_id else None,
                }
                response_json["async_retry"] = {
                    **retry,
                    "tier": tier,
                    "scheduled_at": resolved_now.isoformat(),
                }
                generation.response_json = response_json
                db.commit()

                submit_generation(**submit_payload)
                details[f"tier_{tier}"] += 1
                triggered += 1
        except Exception as exc:
            LOGGER.exception("async_retry_plan_generation_failed generation_id=%s", generation_id)
            errors.append({"generation_id": generation_id, "error": type(exc).__name__, "message": str(exc)})

    return JobResult(scanned_users=scanned, triggered_users=triggered, skipped_users=skipped, errors=errors, details=details)


run_weekly_autopilot_generate = weekly_autopilot_generate
run_async_retry_plan_generation = async_retry_plan_generation


def run_proactive_scan_job(
    *,
    now: datetime | None = None,
    session_factory: sessionmaker | None = None,
    graph_factory: GraphFactory | None = None,
    cooldown_store=None,
) -> JobResult:
    result = ProactiveEngine(
        session_factory=session_factory,
        graph_factory=graph_factory,
        cooldown_store=cooldown_store,
    ).scan(now=now)
    return JobResult(
        scanned_users=result.scanned_users,
        triggered_users=result.triggered_users,
        skipped_users=result.skipped_users,
        errors=result.errors,
        details=result.details,
    )
