from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, Callable
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.cards.plan_card import PLAN_CARD_DEFAULT_CONFIDENCE, PLAN_CARD_DEFAULT_MODE, PLAN_CARD_DEFAULT_SCOPE
from app.cards.wrong_book_card import WRONG_BOOK_CARD_TYPE
from app.core.config import settings
from app.db.session import SessionLocal
from app.generators.retrospective import RetrospectiveInput
from app.models import (
    DailyRetrospective,
    PlanGeneration,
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
from app.services.thread_events import find_latest_card_by_type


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
                    model=settings.deepseek_generator_model,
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
