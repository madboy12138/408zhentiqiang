from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.models import DiagnosticTest, LearningActivity, PlanTask, StudyPlan
from app.services.plan.auto_done import check_and_complete


def _active_plan(db) -> StudyPlan:
    today = date.today()
    plan = StudyPlan(
        user_id=42,
        valid_from=today,
        valid_to=today + timedelta(days=6),
        is_active=True,
    )
    db.add(plan)
    db.flush()
    return plan


def _plan_task(db, *, plan: StudyPlan, task_type: str) -> PlanTask:
    task = PlanTask(
        plan_id=plan.id,
        user_id=42,
        date=plan.valid_from,
        section="DS",
        task_type=task_type,
        task_source="auto",
        point_ids=[] if task_type == "mock_exam" else ["408-DS-1"],
        estimated_minutes=30,
        title=f"{task_type} task",
        sort_order=1,
    )
    db.add(task)
    db.flush()
    return task


def test_check_and_complete_marks_ref_plan_task_done(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    occurred_at = datetime(2026, 4, 25, 10, 0, tzinfo=UTC)
    with SessionLocal() as db:
        plan = _active_plan(db)
        task = _plan_task(db, plan=plan, task_type="practice")
        activity = LearningActivity(
            user_id=42,
            type="practice_session",
            ref_type="plan_task",
            ref_id=str(task.id),
            duration_ms=1000,
            alignment="aligned",
            occurred_at=occurred_at,
        )
        db.add(activity)
        db.flush()

        result = check_and_complete(db, user_id=42, activity=activity)
        db.flush()
        db.refresh(task)

        assert result == {"completed": True, "plan_task_id": str(task.id)}
        assert task.status == "done"
        assert task.completed_at == occurred_at.replace(tzinfo=None)


def test_check_and_complete_matches_active_diagnostic_task(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db)
        task = _plan_task(db, plan=plan, task_type="diagnostic")
        test = DiagnosticTest(user_id=42, level="basic", question_count=8)
        db.add(test)
        db.flush()
        activity = LearningActivity(
            user_id=42,
            type="diagnostic",
            ref_type="diagnostic_test",
            ref_id=str(test.id),
            duration_ms=8000,
            alignment="aligned",
            occurred_at=datetime(2026, 4, 25, 10, 0, tzinfo=UTC),
        )
        db.add(activity)
        db.flush()

        result = check_and_complete(db, user_id=42, activity=activity)
        db.flush()
        refreshed_task = db.scalar(select(PlanTask).where(PlanTask.id == task.id))

        assert result["completed"] is True
        assert refreshed_task.status == "done"
