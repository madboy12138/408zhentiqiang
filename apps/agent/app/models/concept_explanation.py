from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, String, Text, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ConceptExplanation(Base):
    __tablename__ = "concept_explanations"
    __table_args__ = (
        CheckConstraint("subject IN ('DS','CO','OS','CN')", name="ck_concept_explanations_subject"),
        Index(
            "uq_ce_point_shared",
            "point_id",
            unique=True,
            postgresql_where=text("is_shared = TRUE"),
            sqlite_where=text("is_shared = 1"),
        ),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    point_id: Mapped[str] = mapped_column(String(64), nullable=False)
    point_name: Mapped[str] = mapped_column(String(128), nullable=False)
    subject: Mapped[str] = mapped_column(String(4), nullable=False)
    chapter: Mapped[str | None] = mapped_column(String(64), nullable=True)
    explanation_md: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(32), nullable=False, default="deepseek-chat", server_default="deepseek-chat")
    prompt_version: Mapped[str] = mapped_column(String(8), nullable=False, default="1.1", server_default="1.1")
    is_shared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
