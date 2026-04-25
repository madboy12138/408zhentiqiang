from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select

from app.models import Message, Thread, UserProfile
from app.services.plan.autopilot import handle_autopilot_control_intent, is_disable_autopilot_intent


def test_disable_autopilot_intent_detection() -> None:
    assert is_disable_autopilot_intent("我想关掉自动计划") is True
    assert is_disable_autopilot_intent("今天做什么") is False


def test_handle_autopilot_control_intent_clears_profile_and_replies(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        profile = db.get(UserProfile, 42)
        if profile is None:
            profile = UserProfile(user_id=42)
            db.add(profile)
            db.flush()
        profile.onboarding_status = "completed"
        profile.plan_autopilot_adopted_at = datetime(2026, 4, 25, 10, 0, tzinfo=UTC)
        thread = Thread(user_id=42, kind="home")
        db.add(thread)
        db.flush()

        handled = handle_autopilot_control_intent(
            db,
            user_id=42,
            thread=thread,
            text="关掉自动计划",
        )
        db.flush()

        message = db.scalar(select(Message).where(Message.user_id == 42, Message.role == "assistant"))
        assert handled is True
        assert profile.plan_autopilot_adopted_at is None
        assert "已关闭自动计划" in str(message.content)
