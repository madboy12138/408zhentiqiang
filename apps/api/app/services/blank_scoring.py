from __future__ import annotations

import re
from typing import Any

from app.core.rubric_contract import BLANK_RUBRIC_TEMPLATE_KEY, BLANK_RUBRIC_TEMPLATE_VERSION


BLANK_FORMULA_INPUT_MODE = "formula_editor"
BLANK_FORMULA_NORMALIZATION_PROFILE = "formula_latex_v1"
BLANK_SCORER_KEY = "rule_based_blank"
BLANK_RESULT_VIEW_KEY = "blank"


def _normalize_token(value: object) -> str:
    return str(value or "").strip()


def _unwrap_latex_math_delimiters(value: object) -> str:
    text = _normalize_token(value)
    changed = True
    while changed and text:
        changed = False
        if (text.startswith("$$") and text.endswith("$$")) or (text.startswith(r"\[") and text.endswith(r"\]")):
            text = text[2:-2].strip()
            changed = True
            continue
        if (text.startswith("$") and text.endswith("$")) or (text.startswith(r"\(") and text.endswith(r"\)")):
            text = text[1:-1].strip() if text.startswith("$") else text[2:-2].strip()
            changed = True
    return text


def _normalize_decimal_token(token: str) -> str:
    if not re.fullmatch(r"[+-]?\d+\.\d+", token):
        return token
    normalized = re.sub(r"(\.\d*?[1-9])0+$", r"\1", token)
    normalized = re.sub(r"\.0+$", "", normalized)
    return "0" if normalized == "-0" else normalized


def normalize_formula_latex_v1(value: object) -> str:
    text = _unwrap_latex_math_delimiters(value)
    if not text:
        return ""

    text = re.sub(r"\\left", "", text)
    text = re.sub(r"\\right", "", text)
    text = re.sub(r"\\dfrac", r"\\frac", text)
    text = re.sub(r"\\tfrac", r"\\frac", text)
    text = re.sub(r"\s+", "", text)
    text = re.sub(
        r"(?<![A-Za-z\\])[-+]?\d+\.\d+(?![A-Za-z])",
        lambda match: _normalize_decimal_token(match.group(0)),
        text,
    )
    return text.strip()


def parse_blank_aliases(raw_value: object) -> list[str]:
    if isinstance(raw_value, str):
        tokens = re.split(r"[\n,，;；]+", raw_value)
    elif isinstance(raw_value, list):
        tokens = raw_value
    else:
        tokens = []

    aliases: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        item = _normalize_token(token)
        if not item or item in seen:
            continue
        aliases.append(item)
        seen.add(item)
    return aliases


def normalize_blank_rubric_extension(raw_value: object) -> dict[str, Any]:
    source = raw_value if isinstance(raw_value, dict) else {}
    correct_answer = _normalize_token(source.get("correctAnswer"))
    accepted_aliases = parse_blank_aliases(source.get("acceptedAliases"))
    return {
        "inputMode": BLANK_FORMULA_INPUT_MODE,
        "normalizationProfile": BLANK_FORMULA_NORMALIZATION_PROFILE,
        "correctAnswer": correct_answer,
        "acceptedAliases": [item for item in accepted_aliases if item != correct_answer],
        "gradingNotes": _normalize_token(source.get("gradingNotes")),
    }


def build_blank_accepted_answers(extension: dict[str, Any]) -> list[str]:
    answers = [
        _normalize_token(extension.get("correctAnswer")),
        *parse_blank_aliases(extension.get("acceptedAliases")),
    ]
    normalized: list[str] = []
    seen: set[str] = set()
    for answer in answers:
        if not answer or answer in seen:
            continue
        normalized.append(answer)
        seen.add(answer)
    return normalized


def build_blank_scoring_result(
    *,
    question,
    grading_rubric: dict[str, Any] | None,
    answer_text: str,
    item_score: int,
    semantics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rubric = grading_rubric if isinstance(grading_rubric, dict) else {}
    extension = normalize_blank_rubric_extension(rubric.get("extension"))
    accepted_answers = build_blank_accepted_answers(extension)
    normalized_submitted_answer = normalize_formula_latex_v1(answer_text)
    matched_answer = next(
        (
            answer
            for answer in accepted_answers
            if normalize_formula_latex_v1(answer) == normalized_submitted_answer
        ),
        "",
    )
    match_status = (
        "unanswered"
        if not normalized_submitted_answer
        else "matched"
        if matched_answer
        else "unmatched"
    )
    awarded_score = int(item_score or 0) if matched_answer else 0

    if match_status == "matched":
        summary = "填空题答案命中。"
        strengths = ["答案命中标准答案或等价答案。"]
        missing_points: list[str] = []
    elif match_status == "unanswered":
        summary = "未作答，填空题记 0 分。"
        strengths = []
        missing_points = ["未填写答案。"]
    else:
        summary = "填空题答案未命中标准答案。"
        strengths = []
        missing_points = ["未命中标准答案或等价答案。"]

    resolved_semantics = semantics if isinstance(semantics, dict) else {}
    max_score = max(0, int(item_score or 0))
    return {
        "status": "graded",
        "awardedScore": awarded_score,
        "maxScore": max_score,
        "summary": summary,
        "strengths": strengths,
        "missingPoints": missing_points,
        "evidence": [str(answer_text or "").strip()] if str(answer_text or "").strip() else [],
        "rubricTemplateKey": str(
            resolved_semantics.get("rubricTemplateKey") or BLANK_RUBRIC_TEMPLATE_KEY
        ).strip(),
        "rubricVersion": str(
            resolved_semantics.get("rubricVersion") or BLANK_RUBRIC_TEMPLATE_VERSION
        ).strip(),
        "scorerKey": str(resolved_semantics.get("scorerKey") or BLANK_SCORER_KEY).strip(),
        "resultViewKey": str(resolved_semantics.get("resultViewKey") or BLANK_RESULT_VIEW_KEY).strip(),
        "questionTypeCode": str(
            resolved_semantics.get("questionTypeCode") or getattr(question, "question_type", "") or "blank"
        ).strip(),
        "extension": {
            "submittedAnswer": str(answer_text or "").strip(),
            "normalizedSubmittedAnswer": normalized_submitted_answer,
            "matchedAnswer": matched_answer,
            "acceptedAnswers": accepted_answers,
            "matchStatus": match_status,
            "normalizationProfile": extension["normalizationProfile"],
        },
        "totalScore": awarded_score,
        "overallFeedback": summary,
        "subQuestionResults": [],
    }
