from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.message import JSONB_TYPE
from app.db.base import Base


class DiagnosticTest(Base):
    __tablename__ = "diagnostic_tests"
    __table_args__ = (
        CheckConstraint("level IN ('basic','deep')", name="ck_diag_level"),
        CheckConstraint(
            "(level = 'basic' AND parent_test_id IS NULL) OR "
            "(level = 'deep' AND parent_test_id IS NOT NULL)",
            name="ck_diag_level_parent",
        ),
        Index("idx_diag_tests_user_started", "user_id", "started_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False, server_default="basic")
    parent_test_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.diagnostic_tests.id", ondelete="CASCADE"),
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="8")
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    stats_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
