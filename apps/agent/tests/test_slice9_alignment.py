from __future__ import annotations

from datetime import UTC, datetime

from app.models import PlanTask, StudyPlan
from app.services.alignment_service import compute_alignment


def test_compute_alignment_returns_three_levels(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    today = datetime.now(UTC).date()

    with SessionLocal() as db:
        plan = StudyPlan(
            user_id=42,
            valid_from=today,
            valid_to=today,
            is_active=True,
            generation_context_json={"source": "test"},
        )
        db.add(plan)
        db.flush()
        db.add(
            PlanTask(
                plan_id=plan.id,
                user_id=42,
                date=today,
                section="DS",
                task_type="practice",
                task_source="auto",
                point_ids=["ds.linear.array"],
                estimated_minutes=30,
                title="线性表",
                sort_order=1,
            )
        )
        db.commit()

    with SessionLocal() as db:
        assert compute_alignment(db, user_id=42, point_ids=["ds.linear.array"]) == "aligned"
        assert compute_alignment(db, user_id=42, point_ids=["ds.linear.linkedlist"]) == "ad_hoc_nearby"
        assert compute_alignment(db, user_id=42, point_ids=["cn.arch.layering"]) == "ad_hoc_far"
