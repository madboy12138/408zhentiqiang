from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.cards.greeting import GREETING_CARD_TYPE, GREETING_CARD_VERSION
from app.models import UserActivityStreak


def _today() -> date:
    return datetime.now(UTC).date()


def _advance_streak(row: UserActivityStreak, *, today: date) -> tuple[UserActivityStreak, bool]:
    if row.last_active_date == today:
        return row, False
    if row.last_active_date == today - timedelta(days=1):
        row.current_streak_days += 1
    else:
        row.current_streak_days = 1
    row.longest_streak_days = max(row.longest_streak_days, row.current_streak_days)
    row.last_active_date = today
    row.updated_at = datetime.now(UTC)
    return row, True


def _upsert_streak(db: Session, *, user_id: int, today: date) -> tuple[UserActivityStreak, bool]:
    existing = db.get(UserActivityStreak, user_id)
    if existing is not None:
        existing, changed = _advance_streak(existing, today=today)
        db.flush()
        return existing, changed

    row = UserActivityStreak(
        user_id=user_id,
        current_streak_days=1,
        longest_streak_days=1,
        last_active_date=today,
        updated_at=datetime.now(UTC),
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        existing = db.scalar(select(UserActivityStreak).where(UserActivityStreak.user_id == user_id).with_for_update())
        if existing is None:
            raise
        existing, changed = _advance_streak(existing, today=today)
        db.flush()
        return existing, changed
    return row, True


def build_greeting_card(streak: UserActivityStreak) -> dict:
    streak_days = int(streak.current_streak_days or 1)
    return {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": GREETING_CARD_TYPE,
        "card_version": GREETING_CARD_VERSION,
        "state": "active",
        "payload": {
            "title": f"连续学习 {streak_days} 天",
            "message": "今天从一个小任务开始，保持节奏。",
            "streak_days": streak_days,
            "pinned_cards_ref": [],
            "bubbles": [
                {"id": "today_plan", "label": "查看今日计划", "kind": "plan"},
                {"id": "weak_points", "label": "复习薄弱知识点", "kind": "review"},
                {"id": "quick_practice", "label": "做一组选择题", "kind": "practice"},
            ],
        },
        "actions": [],
        "meta": {"source": "system", "journey": "journey_2_daily_first_open", "exam_code": "408"},
    }


def record_daily_home_visit(db: Session, *, user_id: int, today: date | None = None) -> UserActivityStreak | None:
    """v2.3 附录 B.9.1: greeting card 已下线，但每日首访的连续天数副作用仍需保留，
    供首页 Header 等非卡片 UI 组件读取。返回值在未推进 streak（同日重复访问）时为 None。"""
    streak, changed = _upsert_streak(db, user_id=user_id, today=today or _today())
    return streak if changed else None


def maybe_build_daily_greeting_card(db: Session, *, user_id: int, today: date | None = None) -> dict | None:
    streak = record_daily_home_visit(db, user_id=user_id, today=today)
    if streak is None:
        return None
    return build_greeting_card(streak)
