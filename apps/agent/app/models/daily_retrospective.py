from __future__ import annotations

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.message import JSONB_TYPE


class DailyRetrospective(Base):
    __tablename__ = "daily_retrospectives"
    __table_args__ = (
        CheckConstraint("status IN ('pending','active','completed','failed')", name="ck_retros_status"),
        CheckConstraint("0 <= plan_completion_rate AND plan_completion_rate <= 1", name="ck_retros_rate"),
        UniqueConstraint("user_id", "local_date", name="uq_retros_user_date"),
        Index("idx_retros_user_date", "user_id", "local_date"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", server_default="pending")
    total_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    activity_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    plan_completion_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0")
    evidence_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    alignment_breakdown_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    mastery_delta_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    wrong_book_delta_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    streak_snapshot_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    plan_tasks_snapshot_json: Mapped[list] = mapped_column(JSONB_TYPE, nullable=False, default=list)
    agent_summary_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    next_day_suggestions_json: Mapped[list | None] = mapped_column(JSONB_TYPE, nullable=True)
    user_reflection_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_plan_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_plan_tasks_added: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
