from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LearningActivity(Base):
    __tablename__ = "learning_activities"
    __table_args__ = (
        CheckConstraint(
            "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
            "'plan_adoption','practice_session','review_session')",
            name="ck_learning_activities_type",
        ),
        CheckConstraint(
            "ref_type IN ('watch_session','practice_session','question_attempt','review_session',"
            "'review_attempt','concept_explanation','diagnostic_test','self_assessment','plan_task','study_plan')",
            name="ck_learning_activities_ref_type",
        ),
        Index("idx_la_user_occurred", "user_id", "occurred_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("public.users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    ref_type: Mapped[str] = mapped_column(String(32), nullable=False)
    ref_id: Mapped[str] = mapped_column(Text, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    alignment: Mapped[str] = mapped_column(String(16), nullable=False, default="aligned")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
