from __future__ import annotations

from typing import Any

from app.services.blank_scoring import build_blank_scoring_result
from app.services.scoring_contracts import build_scoring_result_contract


def _score_with_rubric(
    *,
    question,
    grading_rubric: dict[str, Any],
    answer_text: str,
    item_score: int,
    scorer_key: str,
    rubric_template_key: str,
    rubric_version: str,
    result_view_key: str,
) -> dict[str, Any]:
    from app.services.subjective_grading_service import call_subjective_grading_model, coerce_grading_output

    model_result = call_subjective_grading_model(
        question=question,
        grading_rubric=grading_rubric,
        answer_text=answer_text,
    )
    coerced = coerce_grading_output(model_result["parsedJson"], grading_rubric)
    return build_scoring_result_contract(
        legacy_result=coerced,
        scorer_key=scorer_key,
        rubric_template_key=rubric_template_key,
        rubric_version=rubric_version,
        result_view_key=result_view_key,
        question_type_code=str(question.question_type or "").strip(),
        max_score=item_score,
        debug={
            "model": model_result.get("model"),
            "baseUrl": model_result.get("baseUrl"),
            "requestId": model_result.get("requestId"),
        },
    )


def score_with_subjective_rubric(
    *,
    question,
    grading_rubric: dict[str, Any],
    answer_text: str,
    item_score: int,
    semantics: dict[str, Any],
) -> dict[str, Any]:
    return _score_with_rubric(
        question=question,
        grading_rubric=grading_rubric,
        answer_text=answer_text,
        item_score=item_score,
        scorer_key="subjective_rubric",
        rubric_template_key=str(semantics.get("rubricTemplateKey") or "").strip(),
        rubric_version=str(semantics.get("rubricVersion") or "").strip(),
        result_view_key=str(semantics.get("resultViewKey") or "subjective").strip(),
    )


def score_with_essay_rubric(
    *,
    question,
    grading_rubric: dict[str, Any],
    answer_text: str,
    item_score: int,
    semantics: dict[str, Any],
) -> dict[str, Any]:
    return _score_with_rubric(
        question=question,
        grading_rubric=grading_rubric,
        answer_text=answer_text,
        item_score=item_score,
        scorer_key="essay",
        rubric_template_key=str(semantics.get("rubricTemplateKey") or "").strip(),
        rubric_version=str(semantics.get("rubricVersion") or "").strip(),
        result_view_key=str(semantics.get("resultViewKey") or "essay").strip(),
    )


def score_with_rule_based_blank(
    *,
    question,
    grading_rubric: dict[str, Any],
    answer_text: str,
    item_score: int,
    semantics: dict[str, Any],
) -> dict[str, Any]:
    return build_blank_scoring_result(
        question=question,
        grading_rubric=grading_rubric,
        answer_text=answer_text,
        item_score=item_score,
        semantics=semantics,
    )
