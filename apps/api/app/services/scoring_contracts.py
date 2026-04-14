from __future__ import annotations

from typing import Any


def _normalize_text_list(values: Any, *, max_length: int = 240) -> list[str]:
    normalized: list[str] = []
    if not isinstance(values, list):
        return normalized
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        normalized.append(text[:max_length])
    return normalized


def collect_result_evidence(legacy_result: dict[str, Any]) -> list[str]:
    evidence: list[str] = []
    for item in legacy_result.get("subQuestionResults") or []:
        if not isinstance(item, dict):
            continue
        quote = str(item.get("evidenceQuote") or "").strip()
        if quote:
            evidence.append(quote[:240])
        for point in item.get("scoringPointResults") or []:
            if not isinstance(point, dict):
                continue
            point_quote = str(point.get("evidenceQuote") or "").strip()
            if point_quote:
                evidence.append(point_quote[:240])
    return list(dict.fromkeys(evidence))


def build_scoring_result_contract(
    *,
    legacy_result: dict[str, Any],
    scorer_key: str,
    rubric_template_key: str,
    rubric_version: str,
    result_view_key: str,
    question_type_code: str,
    max_score: int,
    status: str = "graded",
    debug: dict[str, Any] | None = None,
) -> dict[str, Any]:
    total_score = float(legacy_result.get("totalScore") or 0.0)
    summary = str(legacy_result.get("overallFeedback") or "").strip()
    strengths = _normalize_text_list(legacy_result.get("strengths"), max_length=160)
    missing_points = _normalize_text_list(legacy_result.get("missingPoints"), max_length=160)
    contract = {
        "status": status,
        "awardedScore": round(max(0.0, total_score), 2),
        "maxScore": int(max_score or 0),
        "summary": summary,
        "strengths": strengths,
        "missingPoints": missing_points,
        "evidence": collect_result_evidence(legacy_result),
        "rubricTemplateKey": str(rubric_template_key or "").strip(),
        "rubricVersion": str(rubric_version or "").strip(),
        "scorerKey": str(scorer_key or "").strip(),
        "resultViewKey": str(result_view_key or "").strip(),
        "questionTypeCode": str(question_type_code or "").strip(),
        "extension": {
            "subQuestionResults": legacy_result.get("subQuestionResults") or [],
        },
        "totalScore": round(max(0.0, total_score), 2),
        "overallFeedback": summary,
        "subQuestionResults": legacy_result.get("subQuestionResults") or [],
    }
    if debug:
        contract["debug"] = debug
    return contract
