from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.message import JSONB_TYPE


class DiagnosticAnswer(Base):
    __tablename__ = "diagnostic_answers"
    __table_args__ = (
        UniqueConstraint("test_id", "question_uid", name="uq_diag_ans_test_question"),
        UniqueConstraint("test_id", "sequence_number", name="uq_diag_ans_test_sequence"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    test_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.diagnostic_tests.id", ondelete="CASCADE"),
        nullable=False,
    )
    question_uid: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("public.questions.question_uid"),
        nullable=False,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    user_answer: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False)
    correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    time_spent_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
