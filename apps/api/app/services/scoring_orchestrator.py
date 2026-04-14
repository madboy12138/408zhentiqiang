from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.services.scoring_registry import get_scorer
from app.services.scoring_metadata_service import resolve_question_type_semantics


def score_question_answer(
    db: Session,
    *,
    question,
    grading_rubric: dict[str, Any],
    answer_text: str,
    item_score: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    semantics = resolve_question_type_semantics(
        db,
        exam_code=str(question.exam_code or "").strip(),
        section_code=str(question.section or "").strip(),
        answer_type=str(question.answer_type or "").strip(),
        question_type_code=str(question.question_type or "").strip(),
    )
    scorer_key = str(semantics.get("scorerKey") or "").strip()
    scorer = get_scorer(scorer_key)
    if scorer is None:
        raise ValueError(f"未注册 scorer：{scorer_key or '<empty>'}")
    return scorer(
        question=question,
        grading_rubric=grading_rubric,
        answer_text=answer_text,
        item_score=item_score,
        semantics=semantics,
    ), semantics
