from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserKnowledgeState(Base):
    __tablename__ = "user_knowledge_states"
    __table_args__ = (
        CheckConstraint("mastery_score BETWEEN 0 AND 1", name="ck_uks_mastery"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="ck_uks_confidence"),
        UniqueConstraint("user_id", "point_id", name="uq_uks_user_point"),
        Index("idx_uks_user_mastery", "user_id", "mastery_score"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    point_id: Mapped[str] = mapped_column(String(64), nullable=False)
    mastery_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, server_default="0.000")
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, server_default="0.500")
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
