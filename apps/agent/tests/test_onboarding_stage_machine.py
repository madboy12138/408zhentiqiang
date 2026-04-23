from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select

from app.models import Message, StudyPlan, Thread, ThreadEvent, UserActivityStreak
from tests.helpers import create_home_thread, read_thread_stream


def test_completed_stage_increments_streak_without_emitting_deprecated_cards(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread = create_home_thread(app_client)
    thread_id = UUID(thread["id"])
    message_id = uuid4()
    yesterday = datetime.now(UTC).date() - timedelta(days=1)

    with SessionLocal() as db:
        db.add(
            Message(
                id=message_id,
                thread_id=thread_id,
                user_id=42,
                role="assistant",
                content=[{"type": "text", "text": "existing"}],
                meta={},
            )
        )
        db.add(
            ThreadEvent(
                thread_id=thread_id,
                seq=1,
                message_id=message_id,
                event_name="message.start",
                payload={"message_id": str(message_id), "role": "assistant"},
            )
        )
        db.scalar(select(Thread).where(Thread.id == thread_id)).last_event_seq = 1
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=date.today(),
                valid_to=date.today() + timedelta(days=13),
                is_active=True,
            )
        )
        db.add(
            UserActivityStreak(
                user_id=42,
                current_streak_days=1,
                longest_streak_days=1,
                last_active_date=yesterday,
            )
        )
        db.commit()

    stream_text = read_thread_stream(app_client, thread_id=thread["id"])

    # v2.3 附录 B.9: greeting / home_ask_agent_card 已下线为 UI 组件，
    # home thread 不再追加这两类卡片，stream 上不应再出现它们的 card_type。
    assert '"card_type":"greeting"' not in stream_text
    assert '"card_type":"home_ask_agent_card"' not in stream_text
    with SessionLocal() as db:
        streak = db.get(UserActivityStreak, 42)
        stored_thread = db.get(Thread, thread_id)
    # 副作用：首访仍要推进连续学习天数，供首页 Header 使用。
    assert streak.current_streak_days == 2
    # 没有新增 emission，last_event_seq 维持在前置数据写入的 1。
    assert stored_thread.last_event_seq == 1
