from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from fastapi import status
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import api_error
from app.core.time import now_utc
from app.db.session import SessionLocal
from app.generators.retrospective import SUMMARY_ERROR_KEY, RetrospectiveGenerator, RetrospectiveInput
from app.models import (
    DailyRetrospective,
    LearningActivity,
    PlanTask,
    PracticeSession,
    Question,
    QuestionAttempt,
    ReviewAttempt,
    ReviewSession,
    StudyPlan,
    UserActivityStreak,
    UserKnowledgeState,
    WrongBookItem,
)
from app.prompts import load_prompt
from app.services import background_tasks, deepseek
from app.services.plan import load_latest_plan_card
from app.services.plan.candidates import list_pending_plan_candidates
from app.services.thread_events import append_card_update_event, find_owned_card, patch_message_card


PRACTICE_MASTERY_DELTA_WEIGHT = 0.05
REVIEW_MASTERY_DELTA_WEIGHT = 0.04
_RETROSPECTIVE_GENERATOR = RetrospectiveGenerator()


@dataclass(frozen=True)
class RetrospectiveBuildResult:
    card: dict
    post_commit: Callable[[], None]


class RetrospectiveSummaryPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    affirmation: str | None = Field(default=None, max_length=240)
    issue: str | None = Field(default=None, max_length=240)
    suggestion: str | None = Field(default=None, max_length=240)
    next_day_suggestions: list[str] = Field(default_factory=list, max_length=3)


class NextDayTaskPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = Field(min_length=1, max_length=80)
    section: str
    task_type: str
    point_ids: list[str] = Field(default_factory=list)
    estimated_minutes: int = Field(ge=5, le=180)
    narrative: str | None = Field(default=None, max_length=120)

    @field_validator("section")
    @classmethod
    def normalize_section(cls, value: str) -> str:
        normalized = str(value or "").strip()
        section_map = {"ds": "DS", "co": "CO", "os": "OS", "cn": "CN", "net": "CN"}
        normalized = section_map.get(normalized.lower(), normalized.upper())
        if normalized not in {"DS", "CO", "OS", "CN"}:
            raise ValueError("section invalid")
        return normalized

    @field_validator("task_type")
    @classmethod
    def validate_task_type(cls, value: str) -> str:
        normalized = str(value or "").strip().lower()
        if normalized not in {"practice", "review"}:
            raise ValueError("task_type invalid")
        return normalized


class NextDayPlanPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    tasks: list[NextDayTaskPayload]

    @model_validator(mode="after")
    def validate_count(self) -> "NextDayPlanPayload":
        min_count = int(settings.retrospective_next_day_plan_task_count_min)
        max_count = int(settings.retrospective_next_day_plan_task_count_max)
        if not min_count <= len(self.tasks) <= max_count:
            raise ValueError("tasks count invalid")
        return self


def _today_utc() -> date:
    return now_utc().date()


def _day_window(local_date: date) -> tuple[datetime, datetime]:
    start = datetime.combine(local_date, datetime.min.time(), tzinfo=UTC)
    return start, start + timedelta(days=1)


def _json_dumps(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _summary_and_error(agent_summary_json: dict | None) -> tuple[dict | None, str | None]:
    return _RETROSPECTIVE_GENERATOR.summary_and_error(agent_summary_json)


def _retrospective_actions(row: DailyRetrospective) -> list[dict]:
    return [action.model_dump(mode="json") for action in _RETROSPECTIVE_GENERATOR.actions(row.status)]


def _plan_adjustment_candidates_for_card(db: Session | None, *, user_id: int) -> list[dict]:
    if db is None:
        return []
    from app.services.plan.adjustment_center import refresh_plan_adjustment_candidates

    refresh_plan_adjustment_candidates(db, user_id=user_id)
    return list_pending_plan_candidates(db, user_id=user_id)


def _plan_adjustment_governance_for_card(db: Session | None, *, user_id: int, candidates: list[dict] | None = None) -> dict:
    if db is None:
        return {}
    from app.services.plan.candidates import build_plan_adjustment_governance_summary

    return build_plan_adjustment_governance_summary(db, user_id=user_id, candidates=candidates)


def build_daily_retrospective_card(row: DailyRetrospective, *, db: Session | None = None) -> dict:
    _agent_summary, summary_error = _summary_and_error(row.agent_summary_json)
    candidates = _plan_adjustment_candidates_for_card(db, user_id=int(row.user_id))
    data = RetrospectiveInput.from_record(row).model_copy(
        update={
            "plan_adjustment_candidates": candidates,
            "plan_adjustment_governance": _plan_adjustment_governance_for_card(
                db,
                user_id=int(row.user_id),
                candidates=candidates,
            ),
        }
    )
    return _RETROSPECTIVE_GENERATOR.generate_card(
        data,
        summary_error=summary_error,
    )


def _activities_for_day(db: Session, *, user_id: int, local_date: date) -> list[LearningActivity]:
    start, end = _day_window(local_date)
    return db.scalars(
        select(LearningActivity)
        .where(
            and_(
                LearningActivity.user_id == user_id,
                LearningActivity.occurred_at >= start,
                LearningActivity.occurred_at < end,
            )
        )
        .order_by(LearningActivity.occurred_at.asc())
    ).all()


def _point_ids_by_question_uid(db: Session, *, question_uids: list[str]) -> dict[str, list[str]]:
    if not question_uids:
        return {}
    rows = db.scalars(select(Question).where(Question.question_uid.in_(question_uids))).all()
    return {row.question_uid: list(row.point_ids or []) for row in rows}


def _practice_evidence(db: Session, *, user_id: int, start: datetime, end: datetime, activities: list[LearningActivity]) -> dict:
    attempts = db.scalars(
        select(QuestionAttempt).where(
            and_(
                QuestionAttempt.user_id == user_id,
                QuestionAttempt.submitted_at >= start,
                QuestionAttempt.submitted_at < end,
            )
        )
    ).all()
    session_count = db.scalar(
        select(func.count())
        .select_from(PracticeSession)
        .where(
            and_(
                PracticeSession.user_id == user_id,
                PracticeSession.finished_at >= start,
                PracticeSession.finished_at < end,
            )
        )
    )
    duration_ms = sum(int(item.duration_ms or 0) for item in activities if item.type == "practice_session")
    if duration_ms == 0:
        duration_ms = int(
            db.scalar(
                select(func.coalesce(func.sum(PracticeSession.total_time_ms), 0)).where(
                    and_(
                        PracticeSession.user_id == user_id,
                        PracticeSession.finished_at >= start,
                        PracticeSession.finished_at < end,
                    )
                )
            )
            or 0
        )
    return {
        "session_count": int(session_count or 0),
        "correct": sum(1 for item in attempts if item.correct),
        "total": len(attempts),
        "duration_ms": int(duration_ms or 0),
    }


def _review_evidence(db: Session, *, user_id: int, start: datetime, end: datetime, activities: list[LearningActivity]) -> dict:
    attempts = db.scalars(
        select(ReviewAttempt).where(
            and_(
                ReviewAttempt.user_id == user_id,
                ReviewAttempt.submitted_at >= start,
                ReviewAttempt.submitted_at < end,
            )
        )
    ).all()
    session_count = db.scalar(
        select(func.count())
        .select_from(ReviewSession)
        .where(
            and_(
                ReviewSession.user_id == user_id,
                ReviewSession.finished_at >= start,
                ReviewSession.finished_at < end,
            )
        )
    )
    duration_ms = sum(int(item.duration_ms or 0) for item in activities if item.type == "review_session")
    if duration_ms == 0:
        duration_ms = int(
            db.scalar(
                select(func.coalesce(func.sum(ReviewSession.total_time_ms), 0)).where(
                    and_(
                        ReviewSession.user_id == user_id,
                        ReviewSession.finished_at >= start,
                        ReviewSession.finished_at < end,
                    )
                )
            )
            or 0
        )
    return {
        "session_count": int(session_count or 0),
        "correct": sum(1 for item in attempts if item.correct),
        "total": len(attempts),
        "mastered_added": sum(1 for item in attempts if item.mastered_after),
        "duration_ms": int(duration_ms or 0),
    }


def _task_has_partial_evidence(
    db: Session,
    *,
    task: PlanTask,
    start: datetime,
    end: datetime,
    activities: list[LearningActivity],
) -> bool:
    task_id = str(task.id)
    if any(str(item.ref_id) == task_id for item in activities):
        return True
    # MVP loose signal: opening a linked session counts as partial progress.
    if task.task_type == "practice":
        count = db.scalar(
            select(func.count())
            .select_from(PracticeSession)
            .where(
                and_(
                    PracticeSession.plan_task_id == task.id,
                    PracticeSession.started_at >= start,
                    PracticeSession.started_at < end,
                )
            )
        )
        return int(count or 0) > 0
    if task.task_type == "review":
        count = db.scalar(
            select(func.count())
            .select_from(ReviewSession)
            .where(
                and_(
                    ReviewSession.plan_task_id == task.id,
                    ReviewSession.started_at >= start,
                    ReviewSession.started_at < end,
                )
            )
        )
        return int(count or 0) > 0
    return False


def _plan_tasks_snapshot(
    db: Session,
    *,
    user_id: int,
    local_date: date,
    start: datetime,
    end: datetime,
    activities: list[LearningActivity],
) -> tuple[list[dict], float]:
    tasks = db.scalars(
        select(PlanTask)
        .where(and_(PlanTask.user_id == user_id, PlanTask.date == local_date))
        .order_by(PlanTask.sort_order.asc(), PlanTask.created_at.asc())
    ).all()
    snapshot: list[dict] = []
    done_count = 0
    for task in tasks:
        if task.completed_at is not None or task.manual_completed_at is not None:
            task_status = "done"
            done_count += 1
        elif task.skipped_at is not None:
            task_status = "skipped"
        elif _task_has_partial_evidence(db, task=task, start=start, end=end, activities=activities):
            task_status = "partial"
        else:
            task_status = "missed"
        snapshot.append(
            {
                "task_id": str(task.id),
                "title": task.title,
                "status": task_status,
                "rolled_to_date": task.rolled_to_date.isoformat() if task.rolled_to_date else None,
                "task_type": task.task_type,
                "point_ids": task.point_ids or [],
            }
        )
    rate = float(done_count / len(tasks)) if tasks else 0.0
    return snapshot, rate


def _alignment_breakdown(db: Session, *, activities: list[LearningActivity]) -> dict:
    total = len(activities)
    if total <= 0:
        return {"aligned_pct": 0.0, "ad_hoc_pct": 0.0, "deviation_point_ids": []}

    aligned = sum(1 for item in activities if item.alignment == "aligned")
    deviation_point_ids: list[str] = []
    for item in activities:
        if item.alignment == "aligned":
            continue
        if item.ref_type == "plan_task":
            try:
                task = db.get(PlanTask, UUID(str(item.ref_id)))
            except ValueError:
                task = None
            if task is not None:
                deviation_point_ids.extend(str(point_id) for point_id in (task.point_ids or []))
    deduped = list(dict.fromkeys(deviation_point_ids))
    return {
        "aligned_pct": round(aligned / total, 4),
        "ad_hoc_pct": round((total - aligned) / total, 4),
        "deviation_point_ids": deduped[:10],
    }


def _mastery_delta(db: Session, *, user_id: int, start: datetime, end: datetime) -> dict:
    deltas: dict[str, float] = {}
    practice_attempts = db.scalars(
        select(QuestionAttempt).where(
            and_(QuestionAttempt.user_id == user_id, QuestionAttempt.submitted_at >= start, QuestionAttempt.submitted_at < end)
        )
    ).all()
    review_attempts = db.scalars(
        select(ReviewAttempt).where(
            and_(ReviewAttempt.user_id == user_id, ReviewAttempt.submitted_at >= start, ReviewAttempt.submitted_at < end)
        )
    ).all()
    question_uids = [item.question_uid for item in practice_attempts] + [item.question_uid for item in review_attempts]
    point_map = _point_ids_by_question_uid(db, question_uids=question_uids)
    for attempt in practice_attempts:
        for point_id in point_map.get(attempt.question_uid, []):
            delta = PRACTICE_MASTERY_DELTA_WEIGHT if attempt.correct else -PRACTICE_MASTERY_DELTA_WEIGHT
            deltas[point_id] = deltas.get(point_id, 0.0) + delta
    for attempt in review_attempts:
        for point_id in point_map.get(attempt.question_uid, []):
            delta = REVIEW_MASTERY_DELTA_WEIGHT if attempt.correct else -REVIEW_MASTERY_DELTA_WEIGHT
            deltas[point_id] = deltas.get(point_id, 0.0) + delta

    top_k = int(settings.retrospective_mastery_top_k)
    improved = sorted(((point_id, delta) for point_id, delta in deltas.items() if delta > 0), key=lambda item: item[1], reverse=True)
    dropped = sorted(((point_id, delta) for point_id, delta in deltas.items() if delta < 0), key=lambda item: item[1])
    return {
        "top_improved": [{"point_id": point_id, "delta": round(delta, 4)} for point_id, delta in improved[:top_k]],
        "top_dropped": [{"point_id": point_id, "delta": round(delta, 4)} for point_id, delta in dropped[:top_k]],
    }


def _wrong_book_delta(db: Session, *, user_id: int, start: datetime, end: datetime) -> dict:
    items = db.scalars(
        select(WrongBookItem).where(
            and_(
                WrongBookItem.user_id == user_id,
                WrongBookItem.last_triggered_at >= start,
                WrongBookItem.last_triggered_at < end,
            )
        )
    ).all()
    point_map = _point_ids_by_question_uid(db, question_uids=[item.question_uid for item in items])
    point_ids = []
    for item in items:
        point_ids.extend(point_map.get(item.question_uid, []))
    return {
        "added_count": len(items),
        "point_ids": list(dict.fromkeys(point_ids)),
    }


def _streak_snapshot(db: Session, *, user_id: int) -> dict:
    row = db.get(UserActivityStreak, user_id)
    if row is None:
        return {"current_streak_days": 0, "longest_streak_days": 0, "previous_best_hit_today": False}
    current = int(row.current_streak_days or 0)
    longest = int(row.longest_streak_days or 0)
    return {
        "current_streak_days": current,
        "longest_streak_days": longest,
        "previous_best_hit_today": current > 0 and current >= longest,
    }


def aggregate_previous_day_evidence(db: Session, *, user_id: int, local_date: date) -> dict:
    start, end = _day_window(local_date)
    activities = _activities_for_day(db, user_id=user_id, local_date=local_date)
    total_duration_ms = sum(int(item.duration_ms or 0) for item in activities)
    plan_tasks, plan_completion_rate = _plan_tasks_snapshot(
        db,
        user_id=user_id,
        local_date=local_date,
        start=start,
        end=end,
        activities=activities,
    )
    evidence = {
        "practice": _practice_evidence(db, user_id=user_id, start=start, end=end, activities=activities),
        "review": _review_evidence(db, user_id=user_id, start=start, end=end, activities=activities),
        "concept_explained": {
            "turn_count": sum(1 for item in activities if item.type == "concept_explained"),
            "duration_ms": sum(int(item.duration_ms or 0) for item in activities if item.type == "concept_explained"),
        },
        "diagnostic": {
            "completed": any(item.type == "diagnostic" for item in activities),
            "count": sum(1 for item in activities if item.type == "diagnostic"),
        },
        "self_assessment": {
            "submitted": any(item.type == "self_assessment" for item in activities),
            "count": sum(1 for item in activities if item.type == "self_assessment"),
        },
        "plan_adoption": {"count": sum(1 for item in activities if item.type == "plan_adoption")},
    }
    return {
        "activity_count": len(activities),
        "total_minutes": int(total_duration_ms // 60000),
        "plan_completion_rate": plan_completion_rate,
        "evidence_json": evidence,
        "alignment_breakdown_json": _alignment_breakdown(db, activities=activities),
        "mastery_delta_json": _mastery_delta(db, user_id=user_id, start=start, end=end),
        "wrong_book_delta_json": _wrong_book_delta(db, user_id=user_id, start=start, end=end),
        "streak_snapshot_json": _streak_snapshot(db, user_id=user_id),
        "plan_tasks_snapshot_json": plan_tasks,
    }


def try_build_daily_retrospective(
    db: Session,
    *,
    user_id: int,
    today: date | None = None,
) -> RetrospectiveBuildResult | None:
    current_date = today or _today_utc()
    local_date = current_date - timedelta(days=1)
    existing = db.scalar(
        select(DailyRetrospective)
        .where(and_(DailyRetrospective.user_id == user_id, DailyRetrospective.local_date == local_date))
        .with_for_update()
    )
    if existing is not None:
        return None

    evidence = aggregate_previous_day_evidence(db, user_id=user_id, local_date=local_date)
    if int(evidence["activity_count"] or 0) <= 0:
        return None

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
        return None

    card = build_daily_retrospective_card(row, db=db)
    return RetrospectiveBuildResult(
        card=card,
        post_commit=lambda: submit_retrospective_summary_generation(retrospective_id=str(row.id), card_id=card["card_id"]),
    )


def _summary_context(row: DailyRetrospective) -> dict:
    return {
        "local_date": row.local_date.isoformat(),
        "header": {"total_minutes": int(row.total_minutes or 0), "activity_count": int(row.activity_count or 0)},
        "plan_completion": {"rate": float(row.plan_completion_rate or 0.0), "tasks": row.plan_tasks_snapshot_json or []},
        "evidence": row.evidence_json or {},
        "deviation": row.alignment_breakdown_json or {},
        "mastery": row.mastery_delta_json or {},
        "wrong_book": row.wrong_book_delta_json or {},
        "streak": row.streak_snapshot_json or {},
        "user_reflection_text": row.user_reflection_text,
    }


def _build_summary_messages(row: DailyRetrospective) -> list[dict]:
    _meta, prompt_text = load_prompt("retrospective_summary.md")
    return [{"role": "system", "content": prompt_text}, {"role": "user", "content": _json_dumps(_summary_context(row))}]


def build_fallback_summary(row: DailyRetrospective) -> dict:
    wrong_book = row.wrong_book_delta_json if isinstance(row.wrong_book_delta_json, dict) else {}
    added_count = int(wrong_book.get("added_count") or 0)
    rate = float(row.plan_completion_rate or 0.0)
    return {
        "affirmation": f"昨天完成了 {rate * 100:.0f}% 的计划，共记录 {int(row.activity_count or 0)} 项学习活动。",
        "issue": f"昨天新增 {added_count} 道错题，明天优先复习。" if added_count > 0 else "Agent 暂时无法生成个性化评价，请先参考下方数据继续安排学习。",
        "suggestion": "可以点击生成明日计划，让 Agent 根据昨日进度继续安排任务。",
    }


def _patch_retrospective_card(db: Session, *, user_id: int, card_id: str, patch: dict) -> None:
    located = find_owned_card(db, user_id=user_id, card_id=UUID(str(card_id)))
    patch_message_card(located.message, card_id=UUID(str(card_id)), patch=patch)
    append_card_update_event(db, message=located.message, card_id=UUID(str(card_id)), patch=patch)


async def run_retrospective_summary_generation(*, retrospective_id: str, card_id: str) -> None:
    with SessionLocal() as db:
        row = db.scalar(
            select(DailyRetrospective)
            .where(DailyRetrospective.id == UUID(str(retrospective_id)))
            .with_for_update()
        )
        if row is None or row.status != "pending":
            return
        messages = _build_summary_messages(row)

    try:
        if settings.agent_force_action_error == "daily_retrospective.summary":
            raise deepseek.DeepSeekError("forced_summary_error", "已强制模拟复盘评价失败")
        raw = await deepseek.request_json_completion(
            messages=messages,
            timeout_seconds=int(settings.retrospective_llm_timeout_seconds),
            temperature=0.2,
        )
        parsed = RetrospectiveSummaryPayload.model_validate(raw)
        summary = {
            "affirmation": parsed.affirmation or "",
            "issue": parsed.issue or "",
            "suggestion": parsed.suggestion or "",
        }
        suggestions = [str(item).strip() for item in parsed.next_day_suggestions if str(item).strip()][:3]
        error_payload = None
    except (deepseek.DeepSeekError, ValidationError) as exc:
        code = getattr(exc, "code", "schema_violation")
        message = getattr(exc, "message", str(exc))
        with SessionLocal() as db:
            fallback_row = db.scalar(select(DailyRetrospective).where(DailyRetrospective.id == UUID(str(retrospective_id))))
            if fallback_row is None:
                return
            summary = build_fallback_summary(fallback_row)
        suggestions = []
        error_payload = {"code": str(code), "message": str(message)}

    with SessionLocal() as db:
        try:
            row = db.scalar(
                select(DailyRetrospective)
                .where(DailyRetrospective.id == UUID(str(retrospective_id)))
                .with_for_update()
            )
            if row is None or row.status != "pending":
                db.rollback()
                return
            row.status = "active"
            row.agent_summary_json = {**summary, **({SUMMARY_ERROR_KEY: error_payload} if error_payload else {})}
            row.next_day_suggestions_json = suggestions
            candidates = _plan_adjustment_candidates_for_card(db, user_id=int(row.user_id))
            governance = _plan_adjustment_governance_for_card(db, user_id=int(row.user_id), candidates=candidates)
            patch = _RETROSPECTIVE_GENERATOR.generate_summary_patch(
                summary=summary,
                suggestions=suggestions,
                error_message=error_payload.get("message") if error_payload else None,
                plan_adjustment_candidates=candidates,
                plan_adjustment_governance=governance,
            )
            _patch_retrospective_card(db, user_id=int(row.user_id), card_id=card_id, patch=patch)
            db.commit()
        except Exception:
            db.rollback()
            raise


def submit_retrospective_summary_generation(*, retrospective_id: str, card_id: str) -> None:
    background_tasks.submit(
        lambda: run_retrospective_summary_generation(retrospective_id=retrospective_id, card_id=card_id)
    )


def _load_retrospective(db: Session, *, user_id: int, retrospective_id: str) -> DailyRetrospective:
    row = db.scalar(
        select(DailyRetrospective)
        .where(and_(DailyRetrospective.id == UUID(str(retrospective_id)), DailyRetrospective.user_id == user_id))
        .with_for_update()
    )
    if row is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "retrospective_not_found", "复盘不存在")
    return row


def update_retrospective_reflection(db: Session, *, user_id: int, retrospective_id: str, text: str) -> dict:
    normalized = str(text or "").strip()
    if not normalized:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "empty_reflection", "反思不能为空")
    if len(normalized) > 2000:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "reflection_too_long", "反思文本超长")
    row = _load_retrospective(db, user_id=user_id, retrospective_id=retrospective_id)
    row.user_reflection_text = normalized
    db.flush()
    return {"user_reflection_text": normalized}


def skip_next_plan(db: Session, *, user_id: int, retrospective_id: str) -> dict:
    row = _load_retrospective(db, user_id=user_id, retrospective_id=retrospective_id)
    now = now_utc()
    row.status = "completed"
    row.completed_at = now
    db.flush()
    return {"completed_at": now.isoformat()}


def _rolled_task_payload(task: PlanTask) -> dict:
    return {
        "task_id": str(task.id),
        "title": task.title,
        "task_type": task.task_type,
        "point_ids": task.point_ids or [],
        "rolled_count": int(task.rolled_count or 0),
    }


def _dedupe_point_ids(point_ids: list[str]) -> list[str]:
    return list(dict.fromkeys(str(point_id).strip() for point_id in point_ids if str(point_id).strip()))


def _policy_focus_context(*, wrong_book_point_ids: list[str], weakest_point_ids: list[str]) -> dict:
    new_wrong_book_point_ids = _dedupe_point_ids(wrong_book_point_ids)
    weakest = _dedupe_point_ids(weakest_point_ids)
    return {
        "source": "retrospective_signals",
        "new_wrong_book_point_ids": new_wrong_book_point_ids,
        "weakest_point_ids": weakest,
        "focus_point_ids": _dedupe_point_ids(new_wrong_book_point_ids + weakest)[:5],
    }


def _next_day_plan_context(db: Session, *, row: DailyRetrospective, target_date: date, rolled_tasks: list[PlanTask]) -> dict:
    from app.services.plan.adjustment_center import refresh_plan_adjustment_candidates

    refresh_plan_adjustment_candidates(db, user_id=int(row.user_id))
    wrong_book = row.wrong_book_delta_json if isinstance(row.wrong_book_delta_json, dict) else {}
    weakest = db.scalars(
        select(UserKnowledgeState)
        .where(UserKnowledgeState.user_id == int(row.user_id))
        .order_by(UserKnowledgeState.mastery_score.asc())
        .limit(3)
    ).all()
    wrong_book_point_ids = wrong_book.get("point_ids") if isinstance(wrong_book.get("point_ids"), list) else []
    weakest_point_ids = [item.point_id for item in weakest]
    plan_candidates = list_pending_plan_candidates(db, user_id=int(row.user_id))
    return {
        "target_date": target_date.isoformat(),
        "rolled_tasks": [_rolled_task_payload(task) for task in rolled_tasks],
        "new_wrong_book_point_ids": wrong_book_point_ids,
        "weakest_point_ids": weakest_point_ids,
        "policy_focus": _policy_focus_context(
            wrong_book_point_ids=wrong_book_point_ids,
            weakest_point_ids=weakest_point_ids,
        ),
        "plan_adjustment_candidates": plan_candidates,
        "plan_adjustment_governance": _plan_adjustment_governance_for_card(
            db,
            user_id=int(row.user_id),
            candidates=plan_candidates,
        ),
        "user_reflection_text": row.user_reflection_text,
        "exam_days_remaining": max((settings.default_exam_date - target_date).days, 0),
    }


async def _generate_next_day_tasks(context: dict) -> list[NextDayTaskPayload]:
    _meta, prompt_text = load_prompt("next_day_plan.md")
    messages = [{"role": "system", "content": prompt_text}, {"role": "user", "content": _json_dumps(context)}]
    if settings.agent_force_action_error == "daily_retrospective.next_day_plan":
        raise deepseek.DeepSeekError("forced_next_day_plan_error", "已强制模拟明日计划生成失败")
    raw = await deepseek.request_json_completion(messages=messages, timeout_seconds=int(settings.retrospective_llm_timeout_seconds))
    return NextDayPlanPayload.model_validate(raw).tasks


def _insert_auto_tasks(
    db: Session,
    *,
    plan: StudyPlan,
    user_id: int,
    target_date: date,
    tasks: list[NextDayTaskPayload],
    start_sort_order: int,
) -> int:
    added = 0
    for offset, task in enumerate(tasks, start=1):
        row = PlanTask(
            plan_id=plan.id,
            user_id=user_id,
            date=target_date,
            section=task.section,
            task_type=task.task_type,
            task_source="auto",
            point_ids=list(task.point_ids or []),
            estimated_minutes=int(task.estimated_minutes),
            title=task.title,
            narrative=task.narrative,
            sort_order=start_sort_order + offset,
        )
        db.add(row)
        added += 1
    return added


def regenerate_next_day_plan(db: Session, *, user_id: int, retrospective_id: str, today: date | None = None) -> dict:
    row = _load_retrospective(db, user_id=user_id, retrospective_id=retrospective_id)
    if row.next_plan_generated_at is not None:
        return {
            "next_plan_tasks_added": int(row.next_plan_tasks_added or 0),
            "rolled_count": 0,
            "auto_count": 0,
            "target_date": None,
            "already_generated": True,
            "plan_card_patch": None,
        }

    target_date = max(row.local_date + timedelta(days=1), (today or _today_utc()) + timedelta(days=1))
    plan = db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
        .order_by(StudyPlan.generated_at.desc())
        .with_for_update()
    )
    if plan is None:
        raise api_error(status.HTTP_409_CONFLICT, "active_plan_not_found", "当前没有 active StudyPlan")

    existing_target_count = db.scalar(
        select(func.count())
        .select_from(PlanTask)
        .where(and_(PlanTask.plan_id == plan.id, PlanTask.user_id == user_id, PlanTask.date == target_date))
    )
    if int(existing_target_count or 0) > 0:
        raise api_error(status.HTTP_409_CONFLICT, "target_plan_exists", "目标日期已有计划任务")

    now = now_utc()
    old_tasks = db.scalars(
        select(PlanTask)
        .where(and_(PlanTask.user_id == user_id, PlanTask.date == row.local_date))
        .order_by(PlanTask.sort_order.asc(), PlanTask.created_at.asc())
        .with_for_update()
    ).all()
    rolled_tasks: list[PlanTask] = []
    rolled_count = 0
    max_rolls = int(settings.retrospective_rolled_count_max)
    sort_order = 0
    for task in old_tasks:
        if task.completed_at is not None or task.manual_completed_at is not None or task.skipped_at is not None:
            continue
        if int(task.rolled_count or 0) >= max_rolls:
            task.skipped_at = task.skipped_at or now
            continue
        sort_order += 1
        rolled = PlanTask(
            plan_id=plan.id,
            user_id=user_id,
            date=target_date,
            section=task.section,
            task_type=task.task_type,
            task_source="rollover",
            source=task.source,
            ref_json=task.ref_json,
            point_ids=list(task.point_ids or []),
            estimated_minutes=int(task.estimated_minutes or 0),
            title=task.title,
            narrative=task.narrative,
            sort_order=sort_order,
            rolled_from_task_id=task.id,
            rolled_count=int(task.rolled_count or 0) + 1,
        )
        db.add(rolled)
        db.flush()
        task.rolled_to_date = target_date
        rolled_tasks.append(rolled)
        rolled_count += 1

    auto_count = 0
    ai_error: dict | None = None
    context = _next_day_plan_context(db, row=row, target_date=target_date, rolled_tasks=rolled_tasks)
    try:
        generated_tasks = asyncio.run(_generate_next_day_tasks(context))
        auto_count = _insert_auto_tasks(
            db,
            plan=plan,
            user_id=user_id,
            target_date=target_date,
            tasks=generated_tasks,
            start_sort_order=sort_order,
        )
    except (deepseek.DeepSeekError, ValidationError, ValueError) as exc:
        ai_error = {"code": getattr(exc, "code", "schema_violation"), "message": getattr(exc, "message", str(exc))}

    tasks_added = rolled_count + auto_count
    row.status = "completed"
    row.completed_at = now
    row.next_plan_generated_at = now
    row.next_plan_tasks_added = tasks_added
    db.flush()

    latest_plan_card = load_latest_plan_card(db, user_id=user_id)
    plan_card_patch = {"payload": {"tasks": latest_plan_card["payload"]["tasks"]}} if latest_plan_card is not None else None
    return {
        "next_plan_tasks_added": tasks_added,
        "rolled_count": rolled_count,
        "auto_count": auto_count,
        "target_date": target_date.isoformat(),
        "already_generated": False,
        "ai_error": ai_error,
        "plan_card_patch": plan_card_patch,
    }
