from __future__ import annotations

import re

from app.core.rubric_contract import (
    BLANK_RUBRIC_TEMPLATE_KEY,
    BLANK_RUBRIC_TEMPLATE_VERSION,
    ESSAY_DIMENSIONS,
    ESSAY_RUBRIC_TEMPLATE_KEY,
    ESSAY_RUBRIC_TEMPLATE_VERSION,
    PARTIAL_POLICY_SET,
    RUBRIC_STATUS_SET,
    STRICTNESS_SET,
)
from app.services.blank_scoring import (
    BLANK_FORMULA_INPUT_MODE,
    BLANK_FORMULA_NORMALIZATION_PROFILE,
    normalize_blank_rubric_extension,
)


def parse_sub_questions(raw_value) -> list[dict]:
    if raw_value in (None, "", []):
        return []

    normalized: list[dict] = []

    if isinstance(raw_value, str):
        items = [line.strip() for line in str(raw_value).replace("\r\n", "\n").split("\n") if line.strip()]
        for index, stem in enumerate(items, start=1):
            normalized.append({"id": str(index), "stem": stem})
        return normalized

    if not isinstance(raw_value, list):
        raise ValueError("subQuestions 必须是数组")

    for index, item in enumerate(raw_value, start=1):
        if isinstance(item, str):
            stem = item.strip()
            if not stem:
                continue
            normalized.append({"id": str(index), "stem": stem})
            continue

        if not isinstance(item, dict):
            raise ValueError(f"subQuestions[{index - 1}] 必须是对象")

        stem = str(item.get("stem") or item.get("title") or "").strip()
        if not stem:
            raise ValueError(f"subQuestions[{index - 1}] 缺少 stem")

        entry = {"id": str(item.get("id") or index), "stem": stem}
        raw_max_score = item.get("maxScore")
        if raw_max_score not in (None, ""):
            entry["maxScore"] = parse_score_value(raw_max_score, default=0)
        answer = str(item.get("answer") or "").strip()
        if answer:
            entry["answer"] = answer
        normalized.append(entry)

    return normalized


def parse_score_value(raw_value, *, default: int = 0) -> int:
    try:
        value = float(raw_value)
    except (TypeError, ValueError):
        return int(default)
    return max(int(round(value)), 0)


def parse_alias_list(raw_value) -> list[str]:
    if isinstance(raw_value, str):
        tokens = re.split(r"[\n,，;；]+", raw_value)
    elif isinstance(raw_value, list):
        tokens = raw_value
    else:
        tokens = []

    normalized: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        item = str(token or "").strip()
        if not item or item in seen:
            continue
        normalized.append(item)
        seen.add(item)
    return normalized


def parse_label_list(raw_value) -> list[str]:
    if isinstance(raw_value, list):
        tokens = raw_value
    elif raw_value in (None, ""):
        tokens = []
    else:
        tokens = [raw_value]

    normalized: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        item = str(token or "").strip()
        if not item or item in seen:
            continue
        normalized.append(item)
        seen.add(item)
    return normalized


def parse_index_list(raw_value) -> list[int]:
    if isinstance(raw_value, list):
        tokens = raw_value
    elif raw_value in (None, ""):
        tokens = []
    else:
        tokens = [raw_value]

    normalized: list[int] = []
    seen: set[int] = set()
    for token in tokens:
        try:
            value = int(token)
        except (TypeError, ValueError):
            continue
        if value <= 0 or value in seen:
            continue
        normalized.append(value)
        seen.add(value)
    return normalized


def parse_requires_list(raw_value) -> list[str]:
    return parse_label_list(raw_value)


def parse_boolean_flag(raw_value, *, default: bool = False) -> bool:
    if isinstance(raw_value, bool):
        return raw_value
    if isinstance(raw_value, (int, float)):
        return bool(raw_value)
    text = str(raw_value or "").strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


def parse_partial_policy(raw_value) -> str:
    value = str(raw_value or "allow_partial").strip().lower()
    return value if value in PARTIAL_POLICY_SET else "allow_partial"


def parse_rubric_extension(raw_value) -> dict:
    return dict(raw_value) if isinstance(raw_value, dict) else {}


def create_empty_rubric_scoring_point() -> dict:
    return {
        "title": "",
        "maxScore": 1,
        "description": "",
        "acceptableAliases": [],
        "deductionNotes": "",
        "strictness": "normal",
        "requires": [],
        "blocking": False,
        "partialPolicy": "allow_partial",
    }


def get_essay_dimension_candidate_labels(dimension: dict) -> list[str]:
    key = str(dimension.get("key") or "").strip()
    base_label = str(dimension.get("label") or "").strip()
    alias_map = {
        "task_response": ["问题识别"],
        "argumentation": ["分析展开"],
    }
    ordered_labels = [base_label, *(alias_map.get(key) or [])]
    normalized: list[str] = []
    seen: set[str] = set()
    for label in ordered_labels:
        item = str(label or "").strip()
        if not item or item in seen:
            continue
        normalized.append(item)
        seen.add(item)
    return normalized


def _normalize_essay_dimensions(raw_extension: dict, sub_questions: list[dict]) -> list[dict]:
    raw_dimensions = raw_extension.get("dimensions") if isinstance(raw_extension.get("dimensions"), list) else []
    raw_dimension_map = {
        str(item.get("key") or "").strip(): item
        for item in raw_dimensions
        if isinstance(item, dict) and str(item.get("key") or "").strip()
    }
    normalized: list[dict] = []
    for index, dimension in enumerate(ESSAY_DIMENSIONS):
        raw_dimension = raw_dimension_map.get(dimension["key"], {})
        normalized.append(
            {
                "key": dimension["key"],
                "label": dimension["label"],
                "maxScore": parse_score_value(
                    raw_dimension.get("maxScore"),
                    default=parse_score_value(
                        sub_questions[index].get("maxScore") if index < len(sub_questions) else dimension["maxScore"],
                        default=dimension["maxScore"],
                    ),
                ),
            }
        )
    return normalized


def normalize_essay_rubric_extension(raw_value, sub_questions: list[dict]) -> dict:
    source = parse_rubric_extension(raw_value)
    outline = source.get("outline") if isinstance(source.get("outline"), dict) else {}
    return {
        "dimensions": _normalize_essay_dimensions(source, sub_questions),
        "styleNotes": parse_alias_list(source.get("styleNotes") or []),
        "outline": {
            "expectedSections": parse_alias_list(outline.get("expectedSections") or []),
        },
    }


def normalize_essay_rubric_sub_questions(raw_items) -> list[dict]:
    source_items = raw_items if isinstance(raw_items, list) else []
    normalized_source: list[dict] = []
    for index, item in enumerate(source_items, start=1):
        if not isinstance(item, dict):
            continue
        raw_points = item.get("scoringPoints") if isinstance(item.get("scoringPoints"), list) else []
        scoring_points: list[dict] = []
        for point in raw_points:
            if not isinstance(point, dict):
                continue
            strictness = str(point.get("strictness") or "normal").strip().lower()
            scoring_points.append(
                {
                    "title": str(point.get("title") or "").strip(),
                    "maxScore": parse_score_value(point.get("maxScore"), default=0),
                    "description": str(point.get("description") or "").strip(),
                    "acceptableAliases": parse_alias_list(point.get("acceptableAliases") or []),
                    "deductionNotes": str(point.get("deductionNotes") or "").strip(),
                    "strictness": strictness if strictness in STRICTNESS_SET else "normal",
                    **normalize_dependency_fields(point),
                }
            )
        normalized_source.append(
            {
                "label": str(item.get("label") or f"({index})").strip() or f"({index})",
                "prompt": str(item.get("prompt") or item.get("stem") or "").strip(),
                "maxScore": parse_score_value(item.get("maxScore"), default=0),
                "requires": parse_requires_list(item.get("requires") or []),
                "blocking": parse_boolean_flag(item.get("blocking"), default=False),
                "scoringPoints": scoring_points,
            }
        )

    sub_questions: list[dict] = []
    has_existing_items = bool(normalized_source)
    used_indexes: set[int] = set()
    for index, dimension in enumerate(ESSAY_DIMENSIONS):
        candidate_labels = set(get_essay_dimension_candidate_labels(dimension))
        matched_index = next(
            (
                item_index
                for item_index, item in enumerate(normalized_source)
                if item_index not in used_indexes and str(item.get("label") or "").strip() in candidate_labels
            ),
            None,
        )
        if matched_index is None:
            matched_index = next((item_index for item_index in range(len(normalized_source)) if item_index not in used_indexes), None)
        if matched_index is not None:
            used_indexes.add(matched_index)
            source_item = normalized_source[matched_index]
        else:
            source_item = {}
        scoring_points = source_item.get("scoringPoints") if isinstance(source_item.get("scoringPoints"), list) else []
        fallback_score = (
            parse_score_value(source_item.get("maxScore"), default=dimension["maxScore"])
            if source_item
            else 0 if has_existing_items else dimension["maxScore"]
        )
        sub_questions.append(
            {
                "label": dimension["label"],
                "prompt": str(source_item.get("prompt") or "").strip(),
                "questionType": "reasoning",
                "maxScore": fallback_score,
                "sourceQuestionLabels": ["(1)"],
                "sourceQuestionIndexes": [1],
                "requires": parse_requires_list(source_item.get("requires") or []),
                "blocking": parse_boolean_flag(source_item.get("blocking"), default=False),
                "partialPolicy": "allow_partial",
                "resultAnswer": "",
                "resultAliases": [],
                "resultGradingNotes": "",
                "scoringPoints": scoring_points or [create_empty_rubric_scoring_point()],
            }
        )
    return sub_questions


def normalize_dependency_fields(raw_value) -> dict:
    source = raw_value if isinstance(raw_value, dict) else {}
    return {
        "requires": parse_requires_list(source.get("requires") or []),
        "blocking": parse_boolean_flag(source.get("blocking"), default=False),
        "partialPolicy": parse_partial_policy(source.get("partialPolicy")),
    }


def parse_grading_rubric(
    raw_value,
    *,
    default_status: str = "draft",
    template_key: str = "",
    template_version: str = "",
    question_type: str = "",
) -> dict:
    if raw_value in (None, "", {}, []):
        return {}
    if not isinstance(raw_value, dict):
        raise ValueError("gradingRubric 必须是对象")

    effective_template_key = str(raw_value.get("templateKey") or template_key or "").strip()
    is_essay_rubric = effective_template_key == ESSAY_RUBRIC_TEMPLATE_KEY or str(question_type or "").strip() == "essay"
    is_blank_rubric = effective_template_key == BLANK_RUBRIC_TEMPLATE_KEY or str(question_type or "").strip() == "blank"

    if is_essay_rubric:
        raw_sub_questions = raw_value.get("subQuestions") or []
        if raw_sub_questions and not isinstance(raw_sub_questions, list):
            raise ValueError("gradingRubric.subQuestions 必须是数组")
        sub_questions = normalize_essay_rubric_sub_questions(raw_value.get("subQuestions") or [])
        total_score = sum(parse_score_value(item.get("maxScore"), default=0) for item in sub_questions)
        normalized_status = str(raw_value.get("status") or default_status).strip().lower()
        return {
            "templateKey": ESSAY_RUBRIC_TEMPLATE_KEY,
            "templateVersion": str(raw_value.get("templateVersion") or template_version or ESSAY_RUBRIC_TEMPLATE_VERSION).strip() or ESSAY_RUBRIC_TEMPLATE_VERSION,
            "version": str(raw_value.get("version") or "v2").strip() or "v2",
            "status": normalized_status if normalized_status in RUBRIC_STATUS_SET else default_status,
            "updatedBy": str(raw_value.get("updatedBy") or "").strip(),
            "updatedAt": str(raw_value.get("updatedAt") or "").strip(),
            "totalScore": total_score,
            "subQuestions": sub_questions,
            "extension": normalize_essay_rubric_extension(raw_value.get("extension"), sub_questions),
        }

    if is_blank_rubric:
        raw_sub_questions = raw_value.get("subQuestions") or []
        if raw_sub_questions not in (None, "", []):
            raise ValueError("blank 填空题不支持 gradingRubric.subQuestions")
        normalized_status = str(raw_value.get("status") or default_status).strip().lower()
        extension = normalize_blank_rubric_extension(raw_value.get("extension"))
        if extension["inputMode"] != BLANK_FORMULA_INPUT_MODE:
            raise ValueError("blank 填空题 inputMode 必须是 formula_editor")
        if extension["normalizationProfile"] != BLANK_FORMULA_NORMALIZATION_PROFILE:
            raise ValueError("blank 填空题 normalizationProfile 必须是 formula_latex_v1")
        if normalized_status == "published" and not extension["correctAnswer"]:
            raise ValueError("blank 填空题缺少标准答案")
        return {
            "templateKey": BLANK_RUBRIC_TEMPLATE_KEY,
            "templateVersion": str(raw_value.get("templateVersion") or template_version or BLANK_RUBRIC_TEMPLATE_VERSION).strip() or BLANK_RUBRIC_TEMPLATE_VERSION,
            "version": str(raw_value.get("version") or "v1").strip() or "v1",
            "status": normalized_status if normalized_status in RUBRIC_STATUS_SET else default_status,
            "updatedBy": str(raw_value.get("updatedBy") or "").strip(),
            "updatedAt": str(raw_value.get("updatedAt") or "").strip(),
            "totalScore": parse_score_value(raw_value.get("totalScore"), default=0),
            "subQuestions": [],
            "extension": extension,
        }

    raw_sub_questions = raw_value.get("subQuestions") or []
    if raw_sub_questions and not isinstance(raw_sub_questions, list):
        raise ValueError("gradingRubric.subQuestions 必须是数组")

    sub_questions: list[dict] = []
    for index, item in enumerate(raw_sub_questions, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"gradingRubric.subQuestions[{index - 1}] 必须是对象")

        current_question_type = "result" if str(item.get("questionType") or "").strip() == "result" else "reasoning"
        normalized_item = {
            "label": str(item.get("label") or f"({index})").strip() or f"({index})",
            "prompt": str(item.get("prompt") or item.get("stem") or "").strip(),
            "questionType": current_question_type,
            "maxScore": parse_score_value(item.get("maxScore"), default=0),
            "sourceQuestionLabels": parse_label_list(item.get("sourceQuestionLabels") or []),
            "sourceQuestionIndexes": parse_index_list(item.get("sourceQuestionIndexes") or []),
            **normalize_dependency_fields(item),
        }

        if current_question_type == "result":
            normalized_item["resultAnswer"] = str(item.get("resultAnswer") or "").strip()
            normalized_item["resultAliases"] = parse_alias_list(item.get("resultAliases") or [])
            normalized_item["resultGradingNotes"] = str(item.get("resultGradingNotes") or "").strip()
            normalized_item["scoringPoints"] = []
        else:
            raw_points = item.get("scoringPoints") or []
            if raw_points and not isinstance(raw_points, list):
                raise ValueError(f"gradingRubric.subQuestions[{index - 1}].scoringPoints 必须是数组")
            scoring_points: list[dict] = []
            for point_index, point in enumerate(raw_points, start=1):
                if not isinstance(point, dict):
                    raise ValueError(
                        f"gradingRubric.subQuestions[{index - 1}].scoringPoints[{point_index - 1}] 必须是对象"
                    )
                strictness = str(point.get("strictness") or "normal").strip().lower()
                scoring_points.append(
                    {
                        "title": str(point.get("title") or "").strip(),
                        "maxScore": parse_score_value(point.get("maxScore"), default=0),
                        "description": str(point.get("description") or "").strip(),
                        "acceptableAliases": parse_alias_list(point.get("acceptableAliases") or []),
                        "deductionNotes": str(point.get("deductionNotes") or "").strip(),
                        "strictness": strictness if strictness in STRICTNESS_SET else "normal",
                        **normalize_dependency_fields(point),
                    }
                )
            normalized_item["resultAnswer"] = ""
            normalized_item["resultAliases"] = []
            normalized_item["resultGradingNotes"] = ""
            normalized_item["scoringPoints"] = scoring_points

        sub_questions.append(normalized_item)

    total_score = parse_score_value(raw_value.get("totalScore"), default=0)
    if total_score <= 0 and sub_questions:
        total_score = sum(parse_score_value(item.get("maxScore"), default=0) for item in sub_questions)

    normalized_status = str(raw_value.get("status") or default_status).strip().lower()

    return {
        "templateKey": effective_template_key,
        "templateVersion": str(raw_value.get("templateVersion") or template_version or "v1").strip() or "v1",
        "version": str(raw_value.get("version") or "v1").strip() or "v1",
        "status": normalized_status if normalized_status in RUBRIC_STATUS_SET else default_status,
        "updatedBy": str(raw_value.get("updatedBy") or "").strip(),
        "updatedAt": str(raw_value.get("updatedAt") or "").strip(),
        "totalScore": total_score,
        "subQuestions": sub_questions,
        "extension": parse_rubric_extension(raw_value.get("extension")),
    }
