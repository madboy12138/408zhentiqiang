from datetime import date, datetime

from sqlalchemy import Date, DateTime, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ExamSchedule(Base):
    __tablename__ = "exam_schedules"
    __table_args__ = (
        UniqueConstraint("exam_code", "year", name="uq_exam_schedules_code_year"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    exam_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False, default="")
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    exam_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
