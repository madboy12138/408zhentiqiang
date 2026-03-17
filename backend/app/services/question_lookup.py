from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question


def normalize_question_uid(question_uid: str | None = None) -> str:
    return str(question_uid or "").strip()


def build_legacy_question_key(*, year: int | None = None, question_id: int | None = None) -> str:
    if year is None or question_id is None:
        return ""
    return f"{int(year)}-{int(question_id)}"


def find_question_by_identity(
    db: Session,
    *,
    question_uid: str | None = None,
    year: int | None = None,
    question_id: int | None = None,
) -> Question | None:
    normalized_uid = normalize_question_uid(question_uid)
    if normalized_uid:
        return db.scalar(select(Question).where(Question.question_uid == normalized_uid))

    if year is None or question_id is None:
        return None

    return db.scalar(
        select(Question).where(
            Question.year == int(year),
            Question.question_id == int(question_id),
        )
    )


def build_question_lookup_maps(questions: list[Question]) -> tuple[dict[str, Question], dict[tuple[int, int], Question]]:
    return (
        {str(item.question_uid or "").strip(): item for item in questions if str(item.question_uid or "").strip()},
        {(int(item.year), int(item.question_id)): item for item in questions},
    )
