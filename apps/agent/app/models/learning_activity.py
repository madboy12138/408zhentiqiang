from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LearningActivity(Base):
    __tablename__ = "learning_activities"
    __table_args__ = (
        CheckConstraint(
            "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
            "'plan_adoption','practice_session','review_session','mock_exam_session')",
            name="ck_learning_activities_type",
        ),
        CheckConstraint(
            "ref_type IN ('watch_session','practice_session','question_attempt','review_session',"
            "'review_attempt','concept_explanation','diagnostic_test','self_assessment','plan_task','study_plan')",
            name="ck_learning_activities_ref_type",
        ),
        CheckConstraint(
            "alignment IN ('aligned','ad_hoc_nearby','ad_hoc_far')",
            name="ck_learning_activities_alignment",
        ),
        Index("idx_la_user_occurred", "user_id", "occurred_at"),
        Index(
            "idx_la_ad_hoc_intent",
            "ad_hoc_intent_id",
            postgresql_where=text("ad_hoc_intent_id IS NOT NULL"),
            sqlite_where=text("ad_hoc_intent_id IS NOT NULL"),
        ),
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
    ad_hoc_intent_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.ad_hoc_intents.id", ondelete="SET NULL"),
        nullable=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
