from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.message import JSONB_TYPE


class UserProfile(Base):
    __tablename__ = "user_profile"
    __table_args__ = (
        CheckConstraint(
            "coach_persona IS NULL OR coach_persona IN ('gentle','sparring','balanced')",
            name="ck_user_profile_coach_persona",
        ),
        CheckConstraint(
            "onboarding_status IN ('not_started','in_progress','completed','skipped')",
            name="ck_user_profile_onboarding_status",
        ),
        CheckConstraint(
            "learning_mode IS NULL OR learning_mode IN ('sequential','parallel')",
            name="ck_user_profile_learning_mode",
        ),
        CheckConstraint(
            "primary_subject IS NULL OR primary_subject IN ('DS','CO','OS','CN')",
            name="ck_user_profile_primary_subject",
        ),
        Index("idx_user_profile_onboarding_status", "onboarding_status"),
        {"schema": "kaoyan_agent"},
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("public.users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    coach_persona: Mapped[str | None] = mapped_column(String(16), nullable=True)
    self_assessment_history: Mapped[list] = mapped_column(
        JSONB_TYPE,
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    onboarding_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="not_started",
        server_default="not_started",
    )
    daily_minutes_weekday: Mapped[int | None] = mapped_column(Integer, nullable=True)
    daily_minutes_weekend: Mapped[int | None] = mapped_column(Integer, nullable=True)
    learning_mode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    primary_subject: Mapped[str | None] = mapped_column(String(16), nullable=True)
    exam_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    plan_autopilot_adopted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    onboarding_meta: Mapped[dict] = mapped_column(
        JSONB_TYPE,
        nullable=False,
        default=dict,
        server_default=text("'{}'"),
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )
