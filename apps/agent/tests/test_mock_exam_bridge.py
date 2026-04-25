from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select

from app.models import LearningActivity, PlanTask, StudyPlan
from app.services.mock_exam_bridge import record_mock_exam_submission


def _create_plan_task(db, *, is_active: bool = True) -> PlanTask:
    today = date.today()
    plan = StudyPlan(
        user_id=42,
        valid_from=today,
        valid_to=today + timedelta(days=6),
        is_active=is_active,
        generation_context_json={"rationale": "测试计划"},
    )
    db.add(plan)
    db.flush()
    task = PlanTask(
        plan_id=plan.id,
        user_id=42,
        date=today,
        section="DS",
        task_type="mock_exam",
        exam_code="408",
        mock_exam_year=2025,
        task_source="auto",
        point_ids=[],
        estimated_minutes=180,
        title="2025 年整卷模考",
        narrative="完成 2025 年完整真题。",
        sort_order=1,
    )
    db.add(task)
    db.flush()
    return task


def test_record_mock_exam_submission_completes_matching_active_plan_task(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    occurred_at = datetime(2026, 4, 25, 10, 0, tzinfo=UTC)
    with SessionLocal() as db:
        task = _create_plan_task(db, is_active=True)

        result = record_mock_exam_submission(
            db,
            user_id=42,
            session_id=1001,
            exam_code="408",
            year=2025,
            occurred_at=occurred_at,
            duration_ms=10_800_000,
        )

        db.flush()
        db.refresh(task)
        activity = db.scalar(select(LearningActivity).where(LearningActivity.type == "mock_exam_session"))

        assert result == {"matched": True, "plan_task_id": str(task.id)}
        assert task.status == "done"
        assert task.completed_at == occurred_at.replace(tzinfo=None)
        assert activity is not None
        assert activity.user_id == 42
        assert activity.ref_type == "plan_task"
        assert activity.ref_id == str(task.id)
        assert activity.duration_ms == 10_800_000
        assert activity.alignment == "aligned"


def test_record_mock_exam_submission_ignores_draft_plan(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        task = _create_plan_task(db, is_active=False)

        result = record_mock_exam_submission(
            db,
            user_id=42,
            session_id=1001,
            exam_code="408",
            year=2025,
        )

        db.flush()
        db.refresh(task)
        activity_count = db.scalar(select(func.count()).select_from(LearningActivity))

        assert result["matched"] is False
        assert result["reason"] == "active_plan_missing"
        assert task.status == "pending"
        assert task.completed_at is None
        assert activity_count == 0


def test_record_mock_exam_submission_is_idempotent(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        task = _create_plan_task(db, is_active=True)

        for _ in range(2):
            result = record_mock_exam_submission(
                db,
                user_id=42,
                session_id=1001,
                exam_code="408",
                year=2025,
            )

        db.flush()
        db.refresh(task)
        activity_count = db.scalar(
            select(func.count()).select_from(LearningActivity).where(LearningActivity.type == "mock_exam_session")
        )

        assert task.completed_at is not None
        assert task.status == "done"
        assert activity_count == 1


def test_record_mock_exam_submission_ignores_unmatched_task(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        task = _create_plan_task(db, is_active=True)

        result = record_mock_exam_submission(
            db,
            user_id=42,
            session_id=1001,
            exam_code="408",
            year=2024,
        )

        db.flush()
        db.refresh(task)
        activity_count = db.scalar(select(func.count()).select_from(LearningActivity))

        assert result["matched"] is False
        assert result["reason"] == "plan_task_missing"
        assert task.status == "pending"
        assert task.completed_at is None
        assert activity_count == 0
