from sqlalchemy import Boolean, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class QuestionTypeDefinition(Base):
    __tablename__ = "question_type_definitions"

    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    label: Mapped[str] = mapped_column(String(128), nullable=False)
    allowed_answer_types: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    default_scorer_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    default_result_view_key: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    rubric_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    extension_schema: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
