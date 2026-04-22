from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.message import JSONB_TYPE


class ReviewSession(Base):
    __tablename__ = "review_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress','finished','abandoned')", name="ck_rs_status"),
        CheckConstraint("mode IN ('study','test')", name="ck_rs_mode"),
        CheckConstraint("total_questions BETWEEN 1 AND 50", name="ck_rs_total"),
        CheckConstraint("correct_count BETWEEN 0 AND total_questions", name="ck_rs_correct"),
        UniqueConstraint("thread_id", name="uq_rs_thread"),
        Index("idx_rs_user_started", "user_id", "started_at"),
        Index("idx_rs_plan_task", "plan_task_id"),
        Index(
            "uq_rs_user_in_progress",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'in_progress'"),
            sqlite_where=text("status = 'in_progress'"),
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
    mode: Mapped[str] = mapped_column(String(16), nullable=False, server_default="study")
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_time_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    strategy_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
