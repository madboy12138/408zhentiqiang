from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.message import JSONB_TYPE


class PracticeSession(Base):
    __tablename__ = "practice_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress','finished','abandoned')", name="ck_ps_status"),
        CheckConstraint("mode IN ('study','test')", name="ck_ps_mode"),
        CheckConstraint("total_questions BETWEEN 1 AND 50", name="ck_ps_total"),
        CheckConstraint("correct_count BETWEEN 0 AND total_questions", name="ck_ps_correct"),
        UniqueConstraint("thread_id", name="uq_ps_thread"),
        Index("idx_ps_user_started", "user_id", "started_at"),
        Index("idx_ps_plan_task", "plan_task_id"),
        Index(
            "uq_ps_user_plan_task_in_progress",
            "user_id",
            "plan_task_id",
            unique=True,
            postgresql_where=text("status = 'in_progress' AND plan_task_id IS NOT NULL"),
            sqlite_where=text("status = 'in_progress' AND plan_task_id IS NOT NULL"),
        ),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    thread_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"),
        nullable=False,
    )
    plan_task_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.plan_tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    section: Mapped[str] = mapped_column(String(16), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, server_default="study")
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_time_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    strategy_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
