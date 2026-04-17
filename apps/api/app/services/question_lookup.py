"""题目身份查找辅助工具。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question


def normalize_question_uid(question_uid: str | None = None) -> str:
    return str(question_uid or "").strip()


def find_question_by_identity(
    db: Session,
    *,
    question_uid: str | None = None,
    exam_code: str,
) -> Question | None:
    normalized_uid = normalize_question_uid(question_uid)
    if not normalized_uid:
        return None
    normalized_exam_code = str(exam_code or "").strip()
    if not normalized_exam_code:
        return None
    stmt = select(Question).where(
        Question.question_uid == normalized_uid,
        Question.exam_code == normalized_exam_code,
    )
    return db.scalar(stmt)
