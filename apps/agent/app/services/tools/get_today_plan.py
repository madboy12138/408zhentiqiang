from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import PlanTask, StudyPlan
from app.services.tools.registry import register_tool


class GetTodayPlanArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _today():
    return datetime.now(UTC).date()


def _serialize_task(task: PlanTask) -> dict:
    return {
        "task_id": str(task.id),
        "title": task.title,
        "section": task.section,
        "task_type": task.task_type,
        "estimated_minutes": int(task.estimated_minutes or 0),
        "completed": bool(task.completed_at or task.manual_completed_at),
        "skipped": bool(task.skipped_at),
        "point_ids": task.point_ids or [],
    }


@register_tool(
    name="get_today_plan",
    schema=GetTodayPlanArgs,
    description="Get the user's plan tasks scheduled for today with completion status",
)
def execute(db: Session, *, caller_user_id: int, arguments: dict) -> dict:
    today = _today()
    plan = db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.user_id == caller_user_id, StudyPlan.is_active.is_(True)))
        .order_by(StudyPlan.generated_at.desc())
        .limit(1)
    )
    if plan is None:
        return {
            "plan_id": None,
            "date": today.isoformat(),
            "tasks": [],
            "tasks_count": 0,
            "completed_count": 0,
            "note": "用户尚无 active 学习计划",
        }

    tasks = db.scalars(
        select(PlanTask)
        .where(and_(PlanTask.plan_id == UUID(str(plan.id)), PlanTask.user_id == caller_user_id, PlanTask.date == today))
        .order_by(PlanTask.sort_order.asc(), PlanTask.created_at.asc())
    ).all()
    serialized = [_serialize_task(task) for task in tasks]
    return {
        "plan_id": str(plan.id),
        "date": today.isoformat(),
        "tasks": serialized,
        "tasks_count": len(serialized),
        "completed_count": sum(1 for task in serialized if task["completed"]),
        "note": "" if serialized else "今日暂无计划任务",
    }
