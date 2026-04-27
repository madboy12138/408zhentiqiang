"""Phase 3A 契约: home context 把候选摘要喂给 Agent, 让它在对话时能看见。"""

from __future__ import annotations

from datetime import date, timedelta

from app.models import StudyPlan
from app.services.home_context_service import build_home_context_snapshot
from app.services.plan.candidates import (
    LOW_PRACTICE_SCORE_SOURCE,
    upsert_review_task_candidate,
)


def _seed_active_plan(db, *, user_id: int = 42) -> StudyPlan:
    today = date.today()
    plan = StudyPlan(
        user_id=user_id,
        valid_from=today,
        valid_to=today + timedelta(days=7),
        is_active=True,
        generation_context_json={"rationale": "test"},
    )
    db.add(plan)
    db.flush()
    return plan


def _seed_review_candidate(db, *, user_id: int = 42, signal: str = "sess-1") -> None:
    target = date.today() + timedelta(days=1)
    upsert_review_task_candidate(
        db,
        user_id=user_id,
        source=LOW_PRACTICE_SCORE_SOURCE,
        payload={
            "source": LOW_PRACTICE_SCORE_SOURCE,
            "session_id": signal,
            "source_ref_id": signal,
            "section": "DS",
            "target_date": target.isoformat(),
            "question_uids": [f"q-{signal}"],
            "wrong_question_uids": [f"q-{signal}"],
            "point_ids": ["ds.linear.array"],
            "title": "复习: 数组与顺序表",
            "estimated_minutes": 20,
        },
    )


def test_home_context_surfaces_plan_adjustment_when_candidates_exist(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        _seed_active_plan(db)
        _seed_review_candidate(db)
        db.commit()

    with SessionLocal() as db:
        snapshot = build_home_context_snapshot(db, user_id=42)

    plan_adjustment = snapshot["plan_adjustment"]
    assert plan_adjustment["visible_count"] >= 1
    assert plan_adjustment["review_focus"] is not None
    assert plan_adjustment["review_focus"]["point_ids"] == ["ds.linear.array"]


def test_home_context_plan_adjustment_is_empty_when_no_candidates(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        snapshot = build_home_context_snapshot(db, user_id=42)
    plan_adjustment = snapshot["plan_adjustment"]
    assert plan_adjustment["visible_count"] == 0
    assert plan_adjustment["review_focus"] is None
    assert plan_adjustment["load_reduction"] is None
