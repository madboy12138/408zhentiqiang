from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.message import JSONB_TYPE


class ReviewAttempt(Base):
    __tablename__ = "review_attempts"
    __table_args__ = (
        UniqueConstraint("session_id", "wrong_book_item_id", name="uq_ra_session_item"),
        UniqueConstraint("session_id", "sequence_number", name="uq_ra_session_sequence"),
        UniqueConstraint("card_id", name="uq_ra_card"),
        Index("idx_ra_user_submitted", "user_id", "submitted_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.review_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    wrong_book_item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("public.wrong_book_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    question_uid: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("public.questions.question_uid"),
        nullable=False,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    card_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    user_answer: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False)
    previous_answer_snapshot: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    mastered_after: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    time_spent_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
