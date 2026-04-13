from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def generate_guide_uid() -> str:
    return f"guide_{uuid4().hex}"


class KnowledgeGuide(Base):
    __tablename__ = "knowledge_guides"
    __table_args__ = (
        UniqueConstraint("exam_code", "kind", "section", "chapter_number", "point_id", name="uq_knowledge_guides_target"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    guide_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False, default=generate_guide_uid)
    exam_code: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    section: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    chapter_number: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="")
    point_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False, default="")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    @property
    def subject(self) -> str:
        return self.section
