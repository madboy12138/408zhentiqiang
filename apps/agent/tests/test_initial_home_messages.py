from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from app.cards.self_assessment import SELF_ASSESSMENT_EXAM_CODE
from app.models import SelfAssessment, Thread
from tests.helpers import create_home_thread, create_thread_with_initial_stream, find_first_card, read_thread_stream


def test_initial_home_messages_include_welcome_and_active_self_assessment(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread, stream_text = create_thread_with_initial_stream(app_client)
    card = find_first_card(SessionLocal, card_type="self_assessment")

    assert "欢迎使用 408 备考 Agent" in stream_text
    assert '"type":"card"' in stream_text
    assert card["card_type"] == "self_assessment"
    assert card["state"] == "active"
    assert card["payload"]["subjects"] == ["DS", "CO", "OS", "CN"]
    assert card["actions"][0]["action_id"] == "submit"

    replay_text = read_thread_stream(app_client, thread_id=thread["id"])
    assert "id: 8" not in replay_text
    with SessionLocal() as db:
        stored_thread = db.scalar(select(Thread).where(Thread.id == UUID(thread["id"])))
    # v2.6 Scenario C 骨架：WELCOME_TEXT 消息内多挂了 chips part，content.delta 多一条；
    # 整体事件数从 6 升到 7。
    assert stored_thread.last_event_seq == 7
    assert '"type":"chips"' in stream_text
    assert '"chip_set_id":"onboarding_target"' in stream_text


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
        db.commit()

    create_thread_with_initial_stream(app_client, account="other_user")
    card = find_first_card(SessionLocal, user_id=7, card_type="diagnostic_test")

    assert card["state"] == "active"
    assert card["payload"]["phase"] == "basic"
    assert len(card["payload"]["questions"]) == 8


def test_initial_home_messages_do_not_repeat_after_backend_restart_like_reconnect(app_client) -> None:
    thread = create_home_thread(app_client)
    first_stream = read_thread_stream(app_client, thread_id=thread["id"])
    # v2.6 Scenario C 骨架：greeting 消息新增 chips part 后重连基线事件 ID 从 6 变成 7。
    reconnect_stream = read_thread_stream(app_client, thread_id=thread["id"], last_event_id="7")

    assert "欢迎使用 408 备考 Agent" in first_stream
    assert reconnect_stream == ""
