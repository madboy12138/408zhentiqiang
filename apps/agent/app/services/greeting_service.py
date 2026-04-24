from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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


def record_daily_home_visit(db: Session, *, user_id: int, today: date | None = None) -> UserActivityStreak | None:
    """v2.3 附录 B.9.1: greeting card 已下线，但每日首访的连续天数副作用仍需保留，
    供首页 Header 等非卡片 UI 组件读取。返回值在未推进 streak（同日重复访问）时为 None。"""
    streak, changed = _upsert_streak(db, user_id=user_id, today=today or _today())
    return streak if changed else None
