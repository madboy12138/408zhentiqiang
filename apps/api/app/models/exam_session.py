from datetime import datetime
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ExamSession(Base):
    __tablename__ = "exam_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    exam_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="year_full")
    year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="in_progress")
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=180)
    standard_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=180)
    round_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    duration_source: Mapped[str] = mapped_column(String(32), nullable=False, default="dynamic_v2")
    duration_version: Mapped[str] = mapped_column(String(16), nullable=False, default="v2")
    duration_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    previous_session_id: Mapped[int] = mapped_column(Integer, nullable=True)
    completion_rate_snapshot: Mapped[float] = mapped_column(Float, nullable=True, default=None)
    final_accuracy_snapshot: Mapped[float] = mapped_column(Float, nullable=True, default=None)
    speed_ratio_snapshot: Mapped[float] = mapped_column(Float, nullable=True, default=None)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    objective_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    objective_total_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ExamSessionItem(Base):
    __tablename__ = "exam_session_items"
    __table_args__ = (
        UniqueConstraint("session_id", "question_uid", name="uq_exam_session_item_session_question_uid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    question_uid: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    question_id: Mapped[int] = mapped_column(Integer, nullable=False)
    order_no: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[str] = mapped_column(String(32), nullable=False)
    answer_type: Mapped[str] = mapped_column(String(32), nullable=False)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    @property
    def subject(self) -> str:
        return self.section

    @property
    def type(self) -> str:
        from app.core.exam_fields import to_legacy_question_kind

        return to_legacy_question_kind(self.answer_type)


class ExamSessionAnswer(Base):
    __tablename__ = "exam_session_answers"
    __table_args__ = (
        UniqueConstraint("session_id", "question_uid", name="uq_exam_session_answer_session_question_uid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("exam_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    question_uid: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    selected_option: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    subjective_answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    subjective_answer_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="text")
    subjective_answer_attachment: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    subjective_ocr_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    subjective_ocr_status: Mapped[str] = mapped_column(String(32), nullable=False, default="not_applicable")
    subjective_ocr_warnings: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    subjective_ocr_error: Mapped[str] = mapped_column(Text, nullable=False, default="")
    subjective_ocr_processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    is_marked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=True, default=None)
    score_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    subjective_grading_status: Mapped[str] = mapped_column(String(32), nullable=False, default="not_applicable")
    subjective_grading_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    subjective_grading_result: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    subjective_graded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    subjective_grading_error: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
