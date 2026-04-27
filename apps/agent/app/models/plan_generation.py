from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.message import JSONB_TYPE


class PlanGeneration(Base):
    __tablename__ = "plan_generations"
    __table_args__ = (
        CheckConstraint("status IN ('pending','succeeded','failed')", name="ck_plan_generations_status"),
        CheckConstraint("mode IN ('weekly','long_term')", name="ck_plan_generations_mode"),
        Index("idx_plan_generations_user_created", "user_id", "created_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    diagnostic_test_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.diagnostic_tests.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="pending")
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="weekly", server_default="weekly")
    provider: Mapped[str] = mapped_column(String(32), nullable=False, server_default="deepseek")
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    request_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    response_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
