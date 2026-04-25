from __future__ import annotations

from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.message import JSONB_TYPE


class PlanTask(Base):
    __tablename__ = "plan_tasks"
    __table_args__ = (
        CheckConstraint("task_type IN ('lecture','practice','review','diagnostic','mock_exam')", name="ck_tasks_type"),
        CheckConstraint("task_source IN ('auto','manual','rollover','ad_hoc')", name="ck_tasks_source"),
        CheckConstraint(
            "status IN ('pending','in_progress','done','skipped','rolled_over')",
            name="ck_tasks_status",
        ),
        CheckConstraint("rolled_count BETWEEN 0 AND 3", name="ck_tasks_rolled_count"),
        CheckConstraint("NOT (completed_at IS NOT NULL AND skipped_at IS NOT NULL)", name="ck_tasks_not_both_states"),
        Index("idx_tasks_user_date", "user_id", "date"),
        Index("idx_tasks_plan", "plan_id"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.study_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    section: Mapped[str] = mapped_column(String(16), nullable=False)
    task_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    exam_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    mock_exam_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    task_source: Mapped[str] = mapped_column(String(16), nullable=False, server_default="auto")
    source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ref_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    point_ids: Mapped[list] = mapped_column(JSONB_TYPE, nullable=False, default=list)
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    narrative: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    skipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    manual_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rolled_to_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    rolled_from_task_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.plan_tasks.id"),
        nullable=True,
    )
    rolled_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
