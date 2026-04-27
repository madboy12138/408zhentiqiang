from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.cards.plan_adjustment import PLAN_ADJUSTMENT_CARD_TYPE
from app.models import Message, Thread
from app.services.plan.adjustment_center import sync_plan_adjustment_card_on_home
from app.services.plan.candidates import dismiss_plan_candidate, upsert_review_task_candidate


def _latest_plan_adjustment_card(db, *, user_id: int = 42) -> dict:
    messages = db.scalars(select(Message).where(Message.user_id == user_id).order_by(Message.created_at.desc())).all()
    for message in messages:
        for part in reversed(message.content or []):
            if isinstance(part, dict) and part.get("card_type") == PLAN_ADJUSTMENT_CARD_TYPE:
                return part
    raise AssertionError("plan_adjustment_card not found")


def test_plan_adjustment_home_card_focus_hint_tracks_visible_candidates(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    target_date = date.today() + timedelta(days=1)
    with SessionLocal() as db:
        db.add(Thread(user_id=42, kind="home"))
        candidate = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "phase3b-focus-hint",
                "target_date": target_date.isoformat(),
                "question_uids": ["q-phase3b-focus"],
                "wrong_question_uids": ["q-phase3b-focus"],
                "point_ids": ["ds.linear.array"],
                "title": "复习：数组与顺序表",
            },
        )

        sync_plan_adjustment_card_on_home(db, user_id=42, apply_existing_patch=True)
        active_card = _latest_plan_adjustment_card(db)

        dismiss_plan_candidate(db, user_id=42, candidate_id=str(candidate.id))
        sync_plan_adjustment_card_on_home(db, user_id=42, apply_existing_patch=True)
        completed_card = _latest_plan_adjustment_card(db)

    assert active_card["state"] == "active"
    assert active_card["focus_hint"] is True
    assert active_card["payload"]["pending_count"] == 1
    assert completed_card["state"] == "completed"
    assert completed_card["focus_hint"] is False
    assert completed_card["payload"]["pending_count"] == 0
