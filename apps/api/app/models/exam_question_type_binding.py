from sqlalchemy import Boolean, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ExamQuestionTypeBinding(Base):
    __tablename__ = "exam_question_type_bindings"
    __table_args__ = (
        UniqueConstraint("exam_code", "section_code", "question_type_code", name="uq_exam_question_type_bindings_scope"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    exam_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    section_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    question_type_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    scorer_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    rubric_template_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    rubric_template_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    result_view_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    overrides: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
