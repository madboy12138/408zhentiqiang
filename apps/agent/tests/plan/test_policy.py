from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.models import DiagnosticTest, LearningActivity, PlanTask, StudyPlan
from app.services.plan.policy import evaluate_learning_activity


def _active_plan(db, *, is_active: bool = True) -> StudyPlan:
    today = date.today()
    plan = StudyPlan(
        user_id=42,
        valid_from=today,
        valid_to=today + timedelta(days=6),
        is_active=is_active,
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


def _activity(*, activity_type: str, ref_type: str, ref_id: str) -> LearningActivity:
    return LearningActivity(
        user_id=42,
        type=activity_type,
        ref_type=ref_type,
        ref_id=ref_id,
        duration_ms=1000,
        alignment="aligned" if ref_type == "plan_task" else "ad_hoc_far",
        occurred_at=datetime(2026, 4, 25, 10, 0, tzinfo=UTC),
    )


def _decision_types(result) -> list[str]:
    return [decision.type for decision in result.decisions]


def test_policy_marks_practice_plan_task_done(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db)
        task = _plan_task(db, plan=plan, task_type="practice")
        activity = _activity(activity_type="practice_session", ref_type="plan_task", ref_id=str(task.id))
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)
        db.flush()
        db.refresh(task)

        assert result.completed is True
        assert result.plan_task_id == str(task.id)
        assert "mark_task_done" in _decision_types(result)
        assert "patch_plan_card" in _decision_types(result)
        assert result.plan_card_patch["payload"]["tasks"][0]["status"] == "done"
        assert task.status == "done"


def test_policy_marks_review_plan_task_done(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db)
        task = _plan_task(db, plan=plan, task_type="review")
        activity = _activity(activity_type="review_session", ref_type="plan_task", ref_id=str(task.id))
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)
        db.flush()
        db.refresh(task)

        assert result.completed is True
        assert result.plan_task_id == str(task.id)
        assert task.status == "done"


def test_policy_marks_active_diagnostic_task_done(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db)
        task = _plan_task(db, plan=plan, task_type="diagnostic")
        diagnostic = DiagnosticTest(user_id=42, level="basic", question_count=8)
        db.add(diagnostic)
        db.flush()
        activity = _activity(activity_type="diagnostic", ref_type="diagnostic_test", ref_id=str(diagnostic.id))
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)
        db.flush()
        refreshed = db.scalar(select(PlanTask).where(PlanTask.id == task.id))

        assert result.completed is True
        assert result.plan_task_id == str(task.id)
        assert refreshed.status == "done"


def test_policy_returns_noop_without_active_plan(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db, is_active=False)
        task = _plan_task(db, plan=plan, task_type="diagnostic")
        diagnostic = DiagnosticTest(user_id=42, level="basic", question_count=8)
        db.add(diagnostic)
        db.flush()
        activity = _activity(activity_type="diagnostic", ref_type="diagnostic_test", ref_id=str(diagnostic.id))
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)
        db.flush()
        db.refresh(task)

        assert result.completed is False
        assert result.plan_task_id is None
        assert result.plan_card_patch is None
        assert _decision_types(result) == ["no_op"]
        assert task.status == "pending"


def test_policy_ignores_ad_hoc_concept_activity(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        activity = _activity(activity_type="concept_explained", ref_type="concept_explanation", ref_id="408-DS-1")
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)

        assert result.completed is False
        assert result.plan_task_id is None
        assert _decision_types(result) == ["no_op"]
        assert result.decisions[0].reason == "non_plan_activity"


def test_policy_emits_low_practice_score_decision(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        activity = {
            "type": "practice_session",
            "ref_type": "practice_session",
            "ref_id": "practice-session-1",
            "occurred_at": datetime(2026, 4, 25, 10, 0, tzinfo=UTC),
        }

        result = evaluate_learning_activity(
            db,
            user_id=42,
            activity=activity,
            context={
                "practice_result": {
                    "session_id": "practice-session-1",
                    "correct": 1,
                    "total": 4,
                    "accuracy": 0.25,
                }
            },
        )

        assert "emit_dialog_hook" in _decision_types(result)
        assert result.dialog_hook_context == {
            "practice_result": {
                "session_id": "practice-session-1",
                "correct": 1,
                "total": 4,
                "accuracy": 0.25,
            }
        }


def test_policy_does_not_emit_low_practice_hook_for_passing_score(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        activity = {
            "type": "practice_session",
            "ref_type": "practice_session",
            "ref_id": "practice-session-1",
            "occurred_at": datetime(2026, 4, 25, 10, 0, tzinfo=UTC),
        }

        result = evaluate_learning_activity(
            db,
            user_id=42,
            activity=activity,
            context={
                "practice_result": {
                    "session_id": "practice-session-1",
                    "correct": 3,
                    "total": 4,
                    "accuracy": 0.75,
                }
            },
        )

        assert "emit_dialog_hook" not in _decision_types(result)
        assert result.dialog_hook_context is None
