from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


JSONB_TYPE = JSON().with_variant(JSONB(), "postgresql")


class AdHocIntent(Base):
    __tablename__ = "ad_hoc_intents"
    __table_args__ = (
        CheckConstraint(
            "classified_type IN ('learn_concept','practice_topic','watch_lecture',"
            "'switch_plan','clarify_question','off_topic','out_of_scope')",
            name="ck_ad_hoc_intents_type",
        ),
        CheckConstraint("classified_confidence BETWEEN 0 AND 1", name="ck_ad_hoc_intents_conf"),
        CheckConstraint(
            "alignment IS NULL OR alignment IN ('aligned','ad_hoc_nearby','ad_hoc_far')",
            name="ck_ad_hoc_intents_alignment",
        ),
        Index("idx_ahi_user_created", "user_id", "created_at"),
        Index(
            "idx_ahi_user_alignment",
            "user_id",
            "alignment",
            "created_at",
            postgresql_where=text("alignment IS NOT NULL"),
            sqlite_where=text("alignment IS NOT NULL"),
        ),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    thread_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_message_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.messages.id", ondelete="SET NULL"),
        nullable=True,
    )
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    classified_type: Mapped[str] = mapped_column(String(32), nullable=False)
    classified_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    point_ids_detected: Mapped[list] = mapped_column(JSONB_TYPE, nullable=False, default=list)
    alignment: Mapped[str | None] = mapped_column(String(16), nullable=True)
    out_of_scope: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
