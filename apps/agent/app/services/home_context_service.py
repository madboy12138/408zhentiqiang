from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import PlanGeneration, PlanTask, StudyPlan, User, UserActivityStreak, UserKnowledgeState
from app.services.plan.candidates import build_plan_adjustment_governance_summary


def _today():
    return datetime.now(UTC).date()


def _score(value) -> float:
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def build_today_plan_summary(db: Session, *, user_id: int) -> dict:
    today = _today()
    plan = db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
        .order_by(StudyPlan.generated_at.desc())
        .limit(1)
    )
    if plan is None:
        return {
            "plan_id": None,
            "tasks_count": 0,
            "completed_count": 0,
            "pending_titles": [],
        }

    tasks = db.scalars(
        select(PlanTask)
        .where(and_(PlanTask.plan_id == plan.id, PlanTask.user_id == user_id, PlanTask.date == today))
        .order_by(PlanTask.sort_order.asc(), PlanTask.created_at.asc())
    ).all()
    completed = [task for task in tasks if task.completed_at or task.manual_completed_at]
    pending = [task for task in tasks if not (task.completed_at or task.manual_completed_at or task.skipped_at)]
    return {
        "plan_id": str(plan.id),
        "tasks_count": len(tasks),
        "completed_count": len(completed),
        "pending_titles": [task.title for task in pending[:3]],
    }


def build_mastery_top3_weak(db: Session, *, user_id: int) -> list[dict]:
    rows = db.scalars(
        select(UserKnowledgeState)
        .where(UserKnowledgeState.user_id == user_id)
        .order_by(UserKnowledgeState.mastery_score.asc(), UserKnowledgeState.updated_at.desc())
        .limit(3)
    ).all()
    return [{"point_id": row.point_id, "mastery_score": _score(row.mastery_score)} for row in rows]


def build_plan_generation_status(db: Session, *, user_id: int) -> dict:
    generation = db.scalar(
        select(PlanGeneration)
        .where(and_(PlanGeneration.user_id == user_id, PlanGeneration.status == "pending"))
        .order_by(PlanGeneration.started_at.desc(), PlanGeneration.created_at.desc())
        .limit(1)
    )
    if generation is None:
        return {"state": "idle", "label": None, "generation_id": None}
    return {
        "state": "generating",
        "label": "AI 生成中",
        "generation_id": str(generation.id),
        "started_at": generation.started_at.isoformat() if generation.started_at else None,
    }


def build_home_context_snapshot(db: Session, *, user_id: int) -> dict:
    user = db.scalar(select(User).where(User.id == user_id))
    streak = db.scalar(select(UserActivityStreak).where(UserActivityStreak.user_id == user_id))
    return {
        "source": "home",
        "user_profile": {
            "exam_code": getattr(user, "exam_code", None) if user is not None else None,
            "streak_current": int(streak.current_streak_days or 0) if streak is not None else 0,
            "streak_longest": int(streak.longest_streak_days or 0) if streak is not None else 0,
        },
        "plan_generation_status": build_plan_generation_status(db, user_id=user_id),
        "today_plan_summary": build_today_plan_summary(db, user_id=user_id),
        "mastery_top3_weak": build_mastery_top3_weak(db, user_id=user_id),
        "plan_adjustment": build_plan_adjustment_governance_summary(db, user_id=user_id),
    }
