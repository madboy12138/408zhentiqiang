from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


JSONB_TYPE = JSON().with_variant(JSONB(), "postgresql")


class ThreadEvent(Base):
    __tablename__ = "thread_events"
    __table_args__ = (
        Index("idx_thread_events_message", "message_id"),
        Index(
            "idx_thread_events_deferred_at",
            "deferred_at",
            postgresql_where=text("deferred_at IS NOT NULL"),
            sqlite_where=text("deferred_at IS NOT NULL"),
        ),
        {"schema": "kaoyan_agent"},
    )

    thread_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"),
        primary_key=True,
    )
    seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    message_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.messages.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_name: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False)
    payload_schema_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    deferred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deferred_reason: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
