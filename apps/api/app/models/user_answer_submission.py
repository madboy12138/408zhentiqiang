from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserAnswerSubmission(Base):
    __tablename__ = "user_answer_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    exam_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False, default="")
    question_uid: Mapped[str] = mapped_column(String(64), index=True, nullable=False, default="")
    year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    question_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False)
    selected_option: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    subjective_answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
