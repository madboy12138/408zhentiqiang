from datetime import datetime

from sqlalchemy import DateTime, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.question_identity import generate_question_uid
from app.db.base import Base


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("exam_code", "year", "question_id", name="uq_questions_exam_year_question_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    question_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False, default=generate_question_uid)
    exam_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    question_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    answer_type: Mapped[str] = mapped_column(String(32), nullable=False)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False)
    scorer_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    rubric_template_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    rubric_template_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    result_view_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    section: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    stem: Mapped[str] = mapped_column(Text, nullable=False)
    analysis: Mapped[str] = mapped_column(Text, nullable=False, default="")

    point_ids: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    options: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    answer: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    sub_questions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    grading_rubric: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    grading_rubric_draft: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    @property
    def type(self) -> str:
        from app.core.exam_fields import to_legacy_question_kind

        return to_legacy_question_kind(self.answer_type)

    @property
    def subject(self) -> str:
        return self.section
