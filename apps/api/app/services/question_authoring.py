"""录题场景下 Markdown 与数据库之间的转换辅助工具。"""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exam_fields import answer_type_uses_option_selection, normalize_answer_type
from app.core.question_identity import generate_question_uid
from app.db.session import SessionLocal
from app.models import Question
from app.services.scoring_metadata_service import (
    derive_question_type_semantics_from_config,
    resolve_question_type_semantics,
)

STRICTNESS_SET = {"strict", "normal", "loose"}
RUBRIC_STATUS_SET = {"draft", "published"}
PARTIAL_POLICY_SET = {"allow_partial", "all_or_nothing", "half_if_partial"}
ESSAY_RUBRIC_TEMPLATE_KEY = "essay_rubric"
ESSAY_DIMENSIONS = (
    {"key": "task_response", "label": "审题立意", "maxScore": 5},
    {"key": "organization", "label": "结构组织", "maxScore": 5},
    {"key": "argumentation", "label": "论证内容", "maxScore": 6},
    {"key": "language", "label": "语言表达", "maxScore": 4},
)
SECTION_ALIAS = {
    "题干": "stem",
    "stem": "stem",
    "解析": "analysis",
    "analysis": "analysis",
}
DEFAULT_QUESTION_SOURCE_ROOT = Path(settings.question_content_root).resolve()


def normalize_line_endings(text: str = "") -> str:
    return str(text).replace("\r\n", "\n")


def parse_front_matter(raw_text: str, source_label: str) -> tuple[dict, str]:
    normalized = normalize_line_endings(raw_text)
    if not normalized.startswith("---\n"):
        raise ValueError(f"{source_label} 缺少 front matter")

    end_index = normalized.find("\n---\n", 4)
    if end_index < 0:
        raise ValueError(f"{source_label} front matter 结束标记缺失")

    yaml_text = normalized[4:end_index]
    body = normalized[end_index + 5 :]
    data = yaml.safe_load(yaml_text) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{source_label} front matter 必须是对象")

    return data, body


def parse_sections(markdown: str) -> dict[str, str]:
    content = normalize_line_endings(markdown).strip()
    if not content:
        return {"stem": "", "analysis": ""}

    heading_re = re.compile(r"^##\s+(.+)$", flags=re.MULTILINE)
    headings = list(heading_re.finditer(content))
    if not headings:
        return {"stem": content, "analysis": ""}

    sections: dict[str, str] = {}
    for index, current in enumerate(headings):
        next_heading = headings[index + 1] if index + 1 < len(headings) else None
        raw_title = (current.group(1) or "").strip()
        title = SECTION_ALIAS.get(raw_title, raw_title.lower())

        start = current.end()
        end = next_heading.start() if next_heading else len(content)
        sections[title] = content[start:end].strip()

    return {
        "stem": sections.get("stem", ""),
        "analysis": sections.get("analysis", ""),
    }


def parse_point_ids(raw_value) -> list[str]:
    if isinstance(raw_value, str):
        tokens = re.split(r"[\s,，;；]+", raw_value)
    elif isinstance(raw_value, list):
        tokens = raw_value
    else:
        tokens = []

    normalized: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        point_id = str(token or "").strip()
        if not point_id or point_id in seen:
            continue
        normalized.append(point_id)
        seen.add(point_id)
    return normalized


def parse_options(raw_options) -> list[dict]:
    if raw_options is None:
        return []
    if not isinstance(raw_options, list):
        raise ValueError("options 必须是数组")

    options: list[dict] = []
    seen_keys: set[str] = set()
    for index, item in enumerate(raw_options):
        if not isinstance(item, dict):
            raise ValueError(f"options[{index}] 必须是对象")
        key = str(item.get("key") or "").strip().upper()
        text = str(item.get("text") or "").strip()
        if not key and not text:
            continue
        if not key or not text:
            raise ValueError(f"options[{index}] 必须同时包含 key 和 text")
        if key in seen_keys:
            raise ValueError(f"options[{index}] 的 key 重复：{key}")
        options.append({"key": key, "text": text})
        seen_keys.add(key)
    return options


def normalize_answer_value(raw_value, *, answer_type: str) -> str:
    normalized_answer_type = normalize_answer_type(answer_type)
    if normalized_answer_type == "multiple_choice":
        if isinstance(raw_value, list):
            tokens = raw_value
        else:
            tokens = re.split(r"[\s,，;；]+", str(raw_value or ""))
        seen: set[str] = set()
        normalized_tokens: list[str] = []
        for token in tokens:
            item = str(token or "").strip().upper()
            if not item or item in seen:
                continue
            normalized_tokens.append(item)
            seen.add(item)
        return ",".join(normalized_tokens)
    return str(raw_value or "").strip().upper()


def parse_sub_questions(raw_value) -> list[dict]:
    if raw_value in (None, "", []):
        return []

    normalized: list[dict] = []

    if isinstance(raw_value, str):
        items = [line.strip() for line in normalize_line_endings(raw_value).split("\n") if line.strip()]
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
        answer = str(item.get("answer") or "").strip()
        if answer:
            entry["answer"] = answer
        raw_max_score = item.get("maxScore")
        if raw_max_score not in (None, ""):
            entry["maxScore"] = parse_score_value(raw_max_score, default=0)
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
    for index, dimension in enumerate(ESSAY_DIMENSIONS):
        source_item = next(
            (
                item
                for item in normalized_source
                if str(item.get("label") or "").strip() == dimension["label"]
            ),
            normalized_source[index] if index < len(normalized_source) else {},
        )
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

    if is_essay_rubric:
        raw_sub_questions = raw_value.get("subQuestions") or []
        if raw_sub_questions and not isinstance(raw_sub_questions, list):
            raise ValueError("gradingRubric.subQuestions 必须是数组")
        sub_questions = normalize_essay_rubric_sub_questions(raw_value.get("subQuestions") or [])
        total_score = sum(parse_score_value(item.get("maxScore"), default=0) for item in sub_questions)
        normalized_status = str(raw_value.get("status") or default_status).strip().lower()
        return {
            "templateKey": ESSAY_RUBRIC_TEMPLATE_KEY,
            "templateVersion": str(raw_value.get("templateVersion") or template_version or "v1").strip() or "v1",
            "version": str(raw_value.get("version") or "v2").strip() or "v2",
            "status": normalized_status if normalized_status in RUBRIC_STATUS_SET else default_status,
            "updatedBy": str(raw_value.get("updatedBy") or "").strip(),
            "updatedAt": str(raw_value.get("updatedAt") or "").strip(),
            "totalScore": total_score,
            "subQuestions": sub_questions,
            "extension": normalize_essay_rubric_extension(raw_value.get("extension"), sub_questions),
        }

    raw_sub_questions = raw_value.get("subQuestions") or []
    if raw_sub_questions and not isinstance(raw_sub_questions, list):
        raise ValueError("gradingRubric.subQuestions 必须是数组")

    sub_questions: list[dict] = []
    for index, item in enumerate(raw_sub_questions, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"gradingRubric.subQuestions[{index - 1}] 必须是对象")

        question_type = "result" if str(item.get("questionType") or "").strip() == "result" else "reasoning"
        normalized_item = {
            "label": str(item.get("label") or f"({index})").strip() or f"({index})",
            "prompt": str(item.get("prompt") or item.get("stem") or "").strip(),
            "questionType": question_type,
            "maxScore": parse_score_value(item.get("maxScore"), default=0),
            "sourceQuestionLabels": parse_label_list(item.get("sourceQuestionLabels") or []),
            "sourceQuestionIndexes": parse_index_list(item.get("sourceQuestionIndexes") or []),
            **normalize_dependency_fields(item),
        }

        if question_type == "result":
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


def _resolve_score(data: dict, *, answer_type: str, sub_questions: list[dict], grading_rubric: dict, source_label: str) -> int:
    score = parse_score_value(data.get("score"), default=0)
    if score > 0:
        return score
    if answer_type_uses_option_selection(answer_type):
        raise ValueError(f"{source_label} score 必须是正整数")
    rubric_total = parse_score_value(grading_rubric.get("totalScore"), default=0)
    if rubric_total > 0:
        return rubric_total
    if sub_questions:
        score = sum(parse_score_value(item.get("maxScore"), default=0) for item in sub_questions if isinstance(item, dict))
        if score > 0:
            return score
    raise ValueError(f"{source_label} score 必须是正整数")


def _resolve_question_semantics(
    *,
    exam_code: str,
    section: str,
    answer_type: str,
    question_type: str,
    source_label: str,
) -> dict:
    try:
        with SessionLocal() as db:
            return resolve_question_type_semantics(
                db,
                exam_code=exam_code,
                section_code=section,
                answer_type=answer_type,
                question_type_code=question_type,
            )
    except Exception as exc:
        try:
            return derive_question_type_semantics_from_config(
                exam_code=exam_code,
                section_code=section,
                answer_type=answer_type,
                question_type_code=question_type,
            )
        except ValueError as fallback_exc:
            raise ValueError(f"{source_label} {fallback_exc}") from fallback_exc


def build_question_row_from_source(
    data: dict,
    *,
    stem: str,
    analysis: str,
    source_label: str,
    expected_exam_code: str | None = None,
    expected_year: int | None = None,
) -> dict:
    exam_code = str(data.get("examCode") or expected_exam_code or "").strip()
    question_id = int(data.get("questionId") or 0)
    year = int(data.get("year") or expected_year or 0)
    answer_type = normalize_answer_type(data.get("answerType"))
    question_type = str(data.get("questionType") or "").strip()
    section = str(data.get("section") or "").strip()
    title = str(data.get("title") or "").strip()
    point_ids = parse_point_ids(data.get("pointIds") or [])
    stem_text = str(stem or "").strip()
    analysis_text = str(analysis or data.get("analysis") or "").strip()

    if not exam_code:
        raise ValueError(f"{source_label} 缺少合法 examCode")
    if question_id <= 0:
        raise ValueError(f"{source_label} 缺少合法 questionId")
    if year <= 0:
        raise ValueError(f"{source_label} 缺少合法 year")
    if not answer_type:
        raise ValueError(f"{source_label} answerType 非法")
    if not question_type:
        raise ValueError(f"{source_label} questionType 不能为空")
    if not section:
        raise ValueError(f"{source_label} section 不能为空")
    if not title:
        raise ValueError(f"{source_label} title 不能为空")
    if not point_ids:
        raise ValueError(f"{source_label} pointIds 不能为空")
    if not stem_text:
        raise ValueError(f"{source_label} 必须包含题干")

    options: list[dict] = []
    answer = ""
    sub_questions: list[dict] = []
    grading_rubric: dict = {}
    grading_rubric_draft: dict = {}

    question_semantics = _resolve_question_semantics(
        exam_code=exam_code,
        section=section,
        answer_type=answer_type,
        question_type=question_type,
        source_label=source_label,
    )

    if answer_type_uses_option_selection(answer_type):
        options = parse_options(data.get("options"))
        answer = normalize_answer_value(data.get("answer"), answer_type=answer_type)
        if len(options) < 2:
            raise ValueError(f"{source_label} 客观题 options 至少 2 项")
        option_keys = {item["key"] for item in options}
        if answer_type == "multiple_choice":
            answer_keys = {item for item in answer.split(",") if item}
            if not answer_keys or not answer_keys.issubset(option_keys):
                raise ValueError(f"{source_label} answer 必须命中 options.key")
        else:
            if answer not in option_keys:
                raise ValueError(f"{source_label} answer 必须命中 options.key")
    else:
        answer = str(data.get("answer") or "").strip()
        sub_questions = parse_sub_questions(data.get("subQuestions"))
        grading_rubric = parse_grading_rubric(
            data.get("gradingRubric") or {},
            default_status="published",
            template_key=str(question_semantics.get("rubricTemplateKey") or "").strip(),
            template_version=str(question_semantics.get("rubricVersion") or "").strip(),
            question_type=question_type,
        )
        grading_rubric_draft = parse_grading_rubric(
            data.get("gradingRubricDraft") or {},
            default_status="draft",
            template_key=str(question_semantics.get("rubricTemplateKey") or "").strip(),
            template_version=str(question_semantics.get("rubricVersion") or "").strip(),
            question_type=question_type,
        )

    score = _resolve_score(
        data,
        answer_type=answer_type,
        sub_questions=sub_questions,
        grading_rubric=grading_rubric,
        source_label=source_label,
    )

    return {
        "exam_code": exam_code,
        "year": year,
        "question_id": question_id,
        "answer_type": answer_type,
        "question_type": question_type,
        "scorer_key": str(question_semantics.get("scorerKey") or "").strip(),
        "rubric_template_key": str(question_semantics.get("rubricTemplateKey") or "").strip(),
        "rubric_template_version": str(question_semantics.get("rubricVersion") or "").strip(),
        "result_view_key": str(question_semantics.get("resultViewKey") or "").strip(),
        "section": section,
        "score": score,
        "title": title,
        "stem": stem_text,
        "analysis": analysis_text,
        "point_ids": point_ids,
        "options": options,
        "answer": answer,
        "sub_questions": sub_questions,
        "grading_rubric": grading_rubric,
        "grading_rubric_draft": grading_rubric_draft,
    }


def validate_and_transform_file(file_path: Path, expected_year: int, expected_exam_code: str) -> dict:
    raw_text = file_path.read_text(encoding="utf-8")
    data, markdown_body = parse_front_matter(raw_text, str(file_path))
    sections = parse_sections(markdown_body)
    return build_question_row_from_source(
        data,
        stem=sections["stem"],
        analysis=sections.get("analysis", ""),
        source_label=str(file_path),
        expected_year=expected_year,
        expected_exam_code=expected_exam_code,
    )


def validate_and_transform_payload(payload: dict) -> dict:
    data = {
        "examCode": payload.get("examCode"),
        "questionId": payload.get("questionId") or payload.get("id"),
        "year": payload.get("year"),
        "answerType": payload.get("answerType"),
        "questionType": payload.get("questionType"),
        "section": payload.get("section"),
        "score": payload.get("score"),
        "title": payload.get("title"),
        "pointIds": payload.get("pointIds"),
        "options": payload.get("options"),
        "answer": payload.get("answer"),
        "subQuestions": payload.get("subQuestions"),
        "gradingRubric": payload.get("gradingRubric"),
        "gradingRubricDraft": payload.get("gradingRubricDraft"),
    }
    row = build_question_row_from_source(
        data,
        stem=str(payload.get("stem") or ""),
        analysis=str(payload.get("analysis") or ""),
        source_label="录题草稿",
    )
    question_uid = str(payload.get("questionUid") or "").strip()
    if question_uid:
        row["question_uid"] = question_uid
    return row


def build_question_markdown(row: dict) -> str:
    front_matter = {
        "examCode": row["exam_code"],
        "year": row["year"],
        "questionId": row["question_id"],
        "answerType": row["answer_type"],
        "questionType": row["question_type"],
        "scorerKey": row.get("scorer_key") or "",
        "rubricTemplateKey": row.get("rubric_template_key") or "",
        "rubricVersion": row.get("rubric_template_version") or "",
        "resultViewKey": row.get("result_view_key") or "",
        "section": row["section"],
        "score": row["score"],
        "title": row["title"],
        "pointIds": row["point_ids"],
    }

    if answer_type_uses_option_selection(row["answer_type"]):
        front_matter["options"] = row["options"]
        front_matter["answer"] = row["answer"]
    else:
        if row["answer"]:
            front_matter["answer"] = row["answer"]
        if row["sub_questions"]:
            front_matter["subQuestions"] = row["sub_questions"]
        if row["grading_rubric"]:
            front_matter["gradingRubric"] = row["grading_rubric"]
        if row.get("grading_rubric_draft"):
            front_matter["gradingRubricDraft"] = row["grading_rubric_draft"]

    yaml_text = yaml.safe_dump(
        front_matter,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).strip()

    body_parts = [
        f"---\n{yaml_text}\n---",
        "## 题干",
        row["stem"].strip(),
        "## 解析",
        row["analysis"].strip(),
    ]
    markdown = "\n\n".join(body_parts).strip() + "\n"
    metadata, body = parse_front_matter(markdown, "生成的 Markdown")
    sections = parse_sections(body)
    validated = build_question_row_from_source(
        metadata,
        stem=sections["stem"],
        analysis=sections["analysis"],
        source_label="生成的 Markdown",
    )
    if (
        validated["exam_code"] != row["exam_code"]
        or validated["question_id"] != row["question_id"]
        or validated["year"] != row["year"]
    ):
        raise ValueError("生成的 Markdown 与原始题目数据不一致")
    return markdown


def save_question_markdown(
    row: dict,
    *,
    overwrite: bool = True,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> tuple[Path, str]:
    year_dir = source_root / row["exam_code"] / str(row["year"])
    year_dir.mkdir(parents=True, exist_ok=True)
    file_path = year_dir / f"{row['question_id']}.md"
    if file_path.exists() and not overwrite:
        raise FileExistsError(f"{file_path} 已存在，请开启“覆盖同名源文件”后重试")

    markdown = build_question_markdown(row)
    file_path.write_text(markdown, encoding="utf-8")
    return file_path, markdown


def get_question_source_path(
    exam_code: str,
    year: int,
    question_id: int,
    *,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> Path:
    return source_root / str(exam_code) / str(year) / f"{question_id}.md"


def write_question_markdown_to_path(
    row: dict,
    file_path: Path,
    *,
    overwrite: bool = True,
) -> str:
    if file_path.exists() and not overwrite:
        raise FileExistsError(f"{file_path} 已存在，请开启“覆盖同名源文件”后重试")

    file_path.parent.mkdir(parents=True, exist_ok=True)
    markdown = build_question_markdown(row)
    file_path.write_text(markdown, encoding="utf-8")
    return markdown


def build_question_row_from_model(question: Question) -> dict:
    return {
        "question_uid": question.question_uid,
        "exam_code": question.exam_code,
        "year": question.year,
        "question_id": question.question_id,
        "answer_type": question.answer_type,
        "question_type": question.question_type,
        "scorer_key": question.scorer_key,
        "rubric_template_key": question.rubric_template_key,
        "rubric_template_version": question.rubric_template_version,
        "result_view_key": question.result_view_key,
        "section": question.section,
        "score": question.score,
        "title": question.title,
        "stem": question.stem,
        "analysis": question.analysis,
        "point_ids": list(question.point_ids or []),
        "options": list(question.options or []),
        "answer": question.answer or "",
        "sub_questions": list(question.sub_questions or []),
        "grading_rubric": dict(question.grading_rubric or {}),
        "grading_rubric_draft": dict(question.grading_rubric_draft or {}),
    }


def upsert_question_row(db: Session, row: dict) -> tuple[str, Question]:
    question_uid = str(row.get("question_uid") or "").strip()

    if question_uid:
        existing = db.scalar(select(Question).where(Question.question_uid == question_uid))
        if not existing:
            raise ValueError("题目不存在")

        conflicting = db.scalar(
            select(Question).where(
                Question.exam_code == row["exam_code"],
                Question.year == row["year"],
                Question.question_id == row["question_id"],
                Question.question_uid != question_uid,
            )
        )
        if conflicting:
            raise ValueError("目标考试、年份和题号已被其他题目占用，请先调整编号。")

        existing.exam_code = row["exam_code"]
        existing.answer_type = row["answer_type"]
        existing.question_type = row["question_type"]
        existing.scorer_key = row["scorer_key"]
        existing.rubric_template_key = row["rubric_template_key"]
        existing.rubric_template_version = row["rubric_template_version"]
        existing.result_view_key = row["result_view_key"]
        existing.section = row["section"]
        existing.score = row["score"]
        existing.title = row["title"]
        existing.year = row["year"]
        existing.question_id = row["question_id"]
        existing.stem = row["stem"]
        existing.analysis = row["analysis"]
        existing.point_ids = row["point_ids"]
        existing.options = row["options"]
        existing.answer = row["answer"]
        existing.sub_questions = row["sub_questions"]
        existing.grading_rubric = row["grading_rubric"]
        existing.grading_rubric_draft = row["grading_rubric_draft"]
        db.add(existing)
        db.flush()
        return "updated", existing

    stmt = select(Question).where(
        Question.exam_code == row["exam_code"],
        Question.year == row["year"],
        Question.question_id == row["question_id"],
    )
    existing = db.scalar(stmt)
    if existing:
        raise ValueError("该考试下此编号已存在已发布题目，请先通过题库检索进入编辑。")

    question = Question(question_uid=generate_question_uid(), **row)
    db.add(question)
    db.flush()
    return "inserted", question


def update_question_row(
    db: Session,
    *,
    question_uid: str,
    row: dict,
    source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT,
) -> tuple[Question, dict]:
    existing = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if not existing:
        raise ValueError("题目不存在")

    if (
        existing.exam_code != row["exam_code"]
        or existing.year != row["year"]
        or existing.question_id != row["question_id"]
    ):
        raise ValueError("题目编号不匹配，请通过当前题目的唯一标识继续编辑。")

    target_path = get_question_source_path(existing.exam_code, existing.year, existing.question_id, source_root=source_root)

    merged_row = {
        "question_uid": existing.question_uid,
        **row,
        "exam_code": existing.exam_code,
        "year": existing.year,
        "question_id": existing.question_id,
    }
    markdown = write_question_markdown_to_path(merged_row, target_path, overwrite=True)

    existing.answer_type = row["answer_type"]
    existing.question_type = row["question_type"]
    existing.scorer_key = row["scorer_key"]
    existing.rubric_template_key = row["rubric_template_key"]
    existing.rubric_template_version = row["rubric_template_version"]
    existing.result_view_key = row["result_view_key"]
    existing.section = row["section"]
    existing.score = row["score"]
    existing.title = row["title"]
    existing.stem = row["stem"]
    existing.analysis = row["analysis"]
    existing.point_ids = row["point_ids"]
    existing.options = row["options"]
    existing.answer = row["answer"]
    existing.sub_questions = row["sub_questions"]
    existing.grading_rubric = row["grading_rubric"]
    existing.grading_rubric_draft = row["grading_rubric_draft"]
    db.add(existing)
    db.flush()

    return existing, {
        "markdown": markdown,
    }


def serialize_question_row(row: dict) -> dict:
    return {
        "questionUid": row.get("question_uid") or row.get("questionUid") or "",
        "examCode": row["exam_code"],
        "year": row["year"],
        "questionId": row["question_id"],
        "answerType": row["answer_type"],
        "questionType": row["question_type"],
        "questionTypeCode": row["question_type"],
        "scorerKey": row.get("scorer_key") or "",
        "rubricTemplateKey": row.get("rubric_template_key") or "",
        "rubricVersion": row.get("rubric_template_version") or "",
        "resultViewKey": row.get("result_view_key") or "",
        "section": row["section"],
        "score": row["score"],
        "title": row["title"],
        "stem": row["stem"],
        "analysis": row["analysis"],
        "pointIds": row["point_ids"],
        "options": row["options"],
        "answer": row["answer"],
        "subQuestions": row["sub_questions"],
        "gradingRubric": row["grading_rubric"],
        "gradingRubricDraft": row.get("grading_rubric_draft") or {},
    }
