from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.models import PlanTask, SelfAssessment, StudyPlan
from app.services.plan import (
    apply_rollover_decision,
    build_pending_plan_card,
    build_plan_card_from_plan,
    compute_plan_confidence,
    is_first_plan_for_user,
    mark_rollovers_for_user,
    set_plan_task_status,
)


def _seed_full_self_assessment(db, *, user_id: int) -> None:
    for section in SECTIONS:
        db.add(
            SelfAssessment(
                user_id=user_id,
                exam_code=SELF_ASSESSMENT_EXAM_CODE,
                section=section,
                self_level="basic",
            )
        )
    db.flush()


def test_compute_plan_confidence_high_when_diagnostic_provided(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        assert compute_plan_confidence(db, user_id=42, diagnostic_test_id=uuid4()) == "high"


def test_compute_plan_confidence_medium_when_self_assessment_only(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        _seed_full_self_assessment(db, user_id=42)
        assert compute_plan_confidence(db, user_id=42, diagnostic_test_id=None) == "medium"


def test_compute_plan_confidence_low_when_no_signals(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        assert compute_plan_confidence(db, user_id=42, diagnostic_test_id=None) == "low"


def test_compute_plan_confidence_low_when_partial_self_assessment(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        db.add(
            SelfAssessment(
                user_id=42,
                exam_code=SELF_ASSESSMENT_EXAM_CODE,
                section="DS",
                self_level="basic",
            )
        )
        db.flush()
        assert compute_plan_confidence(db, user_id=42, diagnostic_test_id=None) == "low"


def test_is_first_plan_true_when_user_has_no_plans(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        assert is_first_plan_for_user(db, user_id=42) is True


def test_is_first_plan_false_when_user_already_has_plan(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=date.today(),
                valid_to=date.today() + timedelta(days=6),
                is_active=False,
            )
        )
        db.flush()
        assert is_first_plan_for_user(db, user_id=42) is False


def test_is_first_plan_scoped_per_user(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        db.add(
            StudyPlan(
                user_id=7,
                valid_from=date.today(),
                valid_to=date.today() + timedelta(days=6),
                is_active=False,
            )
        )
        db.flush()
        assert is_first_plan_for_user(db, user_id=42) is True
        assert is_first_plan_for_user(db, user_id=7) is False


def test_build_pending_plan_card_writes_new_fields() -> None:
    card = build_pending_plan_card(
        generation_id=str(uuid4()),
        diagnostic_test_id=None,
        confidence_level="low",
        is_first_plan=True,
    )
    assert card["payload"]["confidence_level"] == "low"
    assert card["payload"]["diagnostic_test_id"] is None
    assert card["meta"]["is_first_plan"] is True
    assert card["meta"]["journey"] == "journey_1_onboarding"


def test_build_pending_plan_card_defaults_preserve_backward_compat() -> None:
    card = build_pending_plan_card(generation_id=str(uuid4()), diagnostic_test_id=str(uuid4()))
    assert card["payload"]["confidence_level"] == "high"
    assert "is_first_plan" not in card["meta"]


def test_build_plan_card_from_plan_writes_new_fields(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = StudyPlan(
            user_id=42,
            valid_from=date.today(),
            valid_to=date.today() + timedelta(days=6),
            is_active=False,
        )
        db.add(plan)
        db.flush()
        task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=date.today(),
            section="ds",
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

        card = build_plan_card_from_plan(
            plan, [task], confidence_level="medium", is_first_plan=True
        )
        assert card["payload"]["confidence_level"] == "medium"
        assert card["payload"]["tasks"][0]["task_type"] == "mock_exam"
        assert card["payload"]["tasks"][0]["status"] == "pending"
        assert card["payload"]["tasks"][0]["exam_code"] == "408"
        assert card["payload"]["tasks"][0]["mock_exam_year"] == 2025
        assert card["meta"]["is_first_plan"] is True


def test_set_plan_task_status_updates_payload_and_timestamps(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = StudyPlan(
            user_id=42,
            valid_from=date.today(),
            valid_to=date.today() + timedelta(days=6),
            is_active=True,
        )
        db.add(plan)
        db.flush()
        task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=date.today(),
            section="DS",
            task_type="practice",
            task_source="auto",
            point_ids=["408-DS-1"],
            estimated_minutes=30,
            title="线性表练习",
            sort_order=1,
        )
        db.add(task)
        db.flush()

        patch = set_plan_task_status(db, user_id=42, plan_task_id=task.id, task_status="done")
        db.flush()
        db.refresh(task)

        assert task.status == "done"
        assert task.completed_at is not None
        assert patch["payload"]["tasks"][0]["status"] == "done"
        assert patch["payload"]["tasks"][0]["completed"] is True


def test_rollover_marks_previous_week_and_moves_to_today(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    today = date(2026, 4, 27)
    with SessionLocal() as db:
        plan = StudyPlan(
            user_id=42,
            valid_from=date(2026, 4, 20),
            valid_to=date(2026, 4, 26),
            is_active=True,
        )
        db.add(plan)
        db.flush()
        task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=date(2026, 4, 24),
            section="OS",
            task_type="review",
            task_source="auto",
            point_ids=["408-OS-1"],
            estimated_minutes=30,
            title="页面置换复习",
            sort_order=1,
        )
        db.add(task)
        db.flush()

        rollover = mark_rollovers_for_user(db, user_id=42, plan=plan, today=today)
        db.refresh(task)

        assert rollover["variant"] == "with_rollover"
        assert rollover["task_ids"] == [str(task.id)]
        assert task.status == "rolled_over"

        patch = apply_rollover_decision(
            db,
            user_id=42,
            task_ids=[str(task.id)],
            decision="today",
            today=today,
        )
        db.flush()
        db.refresh(task)

        assert task.status == "pending"
        assert task.task_source == "rollover"
        assert task.date == today
        assert patch["payload"]["rollover"] is None
