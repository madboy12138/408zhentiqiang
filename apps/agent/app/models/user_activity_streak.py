from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserActivityStreak(Base):
    __tablename__ = "user_activity_streaks"
    __table_args__ = (
        CheckConstraint("current_streak_days >= 0", name="ck_streaks_current"),
        CheckConstraint("longest_streak_days >= 0", name="ck_streaks_longest"),
        {"schema": "kaoyan_agent"},
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("public.users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    current_streak_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    longest_streak_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_active_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
