from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from app.cards.self_assessment import SELF_ASSESSMENT_EXAM_CODE
from app.models import SelfAssessment, Thread, UserProfile
from tests.helpers import create_home_thread, create_thread_with_initial_stream, find_first_card, read_thread_stream


def test_initial_home_messages_include_welcome_and_onboarding_chips(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread, stream_text = create_thread_with_initial_stream(app_client)

    assert "欢迎使用 408 备考 Agent" in stream_text
    assert '"type":"card"' not in stream_text

    replay_text = read_thread_stream(app_client, thread_id=thread["id"])
    assert "id: 5" not in replay_text
    with SessionLocal() as db:
        stored_thread = db.scalar(select(Thread).where(Thread.id == UUID(thread["id"])))
    assert stored_thread.last_event_seq == 4
    assert '"type":"chips"' in stream_text
    assert '"chip_set_id":"onboarding_level_subjects"' in stream_text


def test_initial_home_messages_restore_completed_self_assessment_card(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    submitted_at = datetime.now(UTC)
    with SessionLocal() as db:
        for section, level in {
            "DS": "basic",
            "CO": "intermediate",
            "OS": "basic",
            "CN": "advanced",
        }.items():
            db.add(
                SelfAssessment(
                    user_id=7,
                    exam_code=SELF_ASSESSMENT_EXAM_CODE,
                    section=section,
                    self_level=level,
                    notes="链表不熟" if section == "DS" else None,
                    submitted_at=submitted_at,
                )
            )
        db.add(
            UserProfile(
                user_id=7,
                daily_minutes_weekday=240,
                daily_minutes_weekend=360,
                learning_mode="parallel",
                exam_year=2026,
            )
        )
        db.commit()

    create_thread_with_initial_stream(app_client, account="other_user")
    card = find_first_card(SessionLocal, user_id=7, card_type="diagnostic_test")

    assert card["state"] == "active"
    assert card["payload"]["phase"] == "basic"
    assert len(card["payload"]["questions"]) == 8


def test_initial_home_messages_do_not_repeat_after_backend_restart_like_reconnect(app_client) -> None:
    thread = create_home_thread(app_client)
    first_stream = read_thread_stream(app_client, thread_id=thread["id"])
    reconnect_stream = read_thread_stream(app_client, thread_id=thread["id"], last_event_id="4")

    assert "欢迎使用 408 备考 Agent" in first_stream
    assert reconnect_stream == ""
