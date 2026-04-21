from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WrongBookItem(Base):
    """Mirror of apps/api/app/models/wrong_book_item.py; keep the table shape in sync."""

    __tablename__ = "wrong_book_items"
    __table_args__ = (
        UniqueConstraint("user_id", "question_uid", name="uq_wrong_book_user_question_uid"),
        {"schema": "public"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("public.users.id", ondelete="CASCADE"), index=True, nullable=False)
    exam_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False, default="")
    question_uid: Mapped[str] = mapped_column(String(64), index=True, nullable=False, default="")
    year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    question_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
