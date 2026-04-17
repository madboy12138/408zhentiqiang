from __future__ import annotations

import re
from pathlib import Path

from app.core.exam_fields import (
    answer_type_uses_formula_submission,
    answer_type_uses_option_selection,
    normalize_answer_type,
)
from app.core.syllabus_config import require_canonical_syllabus_point_ids
from app.db.session import SessionLocal
from app.services.scoring_metadata_service import (
    derive_question_type_semantics_from_config,
    resolve_question_type_semantics,
)

from .markdown_codec import parse_front_matter, parse_sections
from .rubric_schema import parse_grading_rubric, parse_score_value, parse_sub_questions


FORMULA_COMMAND_RE = re.compile(
    r"\\(?:frac|dfrac|tfrac|sqrt|sum|prod|int|oint|lim|sin|cos|tan|cot|sec|csc|ln|log|exp|partial|mathrm|mathbb|mathbf|left|right|begin|end|mid|times|cdot)\b"
)
LITERAL_ESCAPED_NEWLINE_RE = re.compile(r"\\n(?![A-Za-z])")
FORMULA_IGNORED_REGION_PATTERNS = (
    re.compile(r"```[\s\S]*?```"),
    re.compile(r"~~~[\s\S]*?~~~"),
    re.compile(r"`[^`\n]*`"),
    re.compile(r"!\[[^\]]*]\([^)\n]*\)"),
)
PLACEHOLDER_ANSWER_SUFFIXES = ("见解析", "见参考立意")
PLACEHOLDER_ANSWER_EXACT = {"参考立意"}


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


def _mask_formula_ignored_regions(text: str) -> str:
    masked = text
    for pattern in FORMULA_IGNORED_REGION_PATTERNS:
        masked = pattern.sub(lambda match: " " * len(match.group(0)), masked)
    return masked


def _is_unescaped_dollar(text: str, index: int) -> bool:
    if text[index] != "$":
        return False
    backslash_count = 0
    cursor = index - 1
    while cursor >= 0 and text[cursor] == "\\":
        backslash_count += 1
        cursor -= 1
    return backslash_count % 2 == 0


def _mask_math_regions(text: str) -> tuple[str, str | None, int | None]:
    output: list[str] = []
    state: str | None = None
    open_index: int | None = None
    index = 0

    while index < len(text):
        if _is_unescaped_dollar(text, index):
            token_length = 2 if index + 1 < len(text) and text[index + 1] == "$" else 1
            token_kind = "display" if token_length == 2 else "inline"

            if state is None:
                state = token_kind
                open_index = index
                output.extend(" " * token_length)
                index += token_length
                continue

            if state == token_kind:
                state = None
                open_index = None
                output.extend(" " * token_length)
                index += token_length
                continue

        output.append(" " if state else text[index])
        index += 1

    return "".join(output), state, open_index


def _build_formula_preview(text: str, start: int, *, width: int = 40) -> str:
    fragment = text[start : start + width]
    return " ".join(fragment.replace("\r", " ").replace("\n", " ").split())


def _validate_formula_text(field_path: str, raw_text: str, *, source_label: str) -> None:
    text = str(raw_text or "")
    if not text.strip():
        return

    masked = _mask_formula_ignored_regions(text)

    literal_newline_match = LITERAL_ESCAPED_NEWLINE_RE.search(masked)
    if literal_newline_match:
        preview = _build_formula_preview(text, literal_newline_match.start())
        raise ValueError(f"{source_label} {field_path} 检测到字面量 \\n 残留，请改为真实换行：{preview}")

    inline_delimiter_match = re.search(r"\\\(", masked)
    if inline_delimiter_match:
        preview = _build_formula_preview(text, inline_delimiter_match.start())
        raise ValueError(f"{source_label} {field_path} 使用了不支持的公式定界符 \\( \\)，请改为 $...$：{preview}")

    display_delimiter_match = re.search(r"\\\[", masked)
    if display_delimiter_match:
        preview = _build_formula_preview(text, display_delimiter_match.start())
        raise ValueError(f"{source_label} {field_path} 使用了不支持的公式定界符 \\[ \\]，请改为 $$...$$：{preview}")

    math_masked, unclosed_kind, open_index = _mask_math_regions(masked)
    if unclosed_kind:
        preview = _build_formula_preview(text, open_index or 0)
        raise ValueError(f"{source_label} {field_path} 数学定界符未闭合：{preview}")

    bare_command_match = FORMULA_COMMAND_RE.search(math_masked)
    if bare_command_match:
        preview = _build_formula_preview(text, bare_command_match.start())
        raise ValueError(f"{source_label} {field_path} 检测到未包裹的 LaTeX 公式：{preview}")


def _validate_formula_fields(
    *,
    source_label: str,
    stem_text: str,
    analysis_text: str,
    options: list[dict],
    sub_questions: list[dict],
    grading_rubric: dict,
    answer_type: str,
) -> None:
    _validate_formula_text("stem", stem_text, source_label=source_label)
    _validate_formula_text("analysis", analysis_text, source_label=source_label)

    for index, option in enumerate(options):
        _validate_formula_text(f"options[{index}].text", str(option.get("text") or ""), source_label=source_label)

    for index, item in enumerate(sub_questions):
        _validate_formula_text(f"subQuestions[{index}].stem", str(item.get("stem") or ""), source_label=source_label)

    if answer_type_uses_formula_submission(answer_type):
        extension = grading_rubric.get("extension") if isinstance(grading_rubric, dict) else {}
        correct_answer = extension.get("correctAnswer") if isinstance(extension, dict) else ""
        _validate_formula_text("gradingRubric.extension.correctAnswer", str(correct_answer or ""), source_label=source_label)


def _normalize_answer_marker(text: str) -> str:
    normalized = str(text or "").strip()
    normalized = re.sub(r"\s+", "", normalized)
    normalized = re.sub(r"[。．.，,；;：:、!！?？]+$", "", normalized)
    return normalized


def _is_placeholder_answer_text(text: str) -> bool:
    normalized = _normalize_answer_marker(text)
    if not normalized:
        return False
    if normalized in PLACEHOLDER_ANSWER_EXACT:
        return True
    return any(normalized.endswith(suffix) for suffix in PLACEHOLDER_ANSWER_SUFFIXES)


def _build_sub_question_path(index: int) -> str:
    return f"subQuestions[{index}]"


def _validate_subjective_answer_fields(*, source_label: str, answer: str, sub_questions: list[dict]) -> None:
    if _is_placeholder_answer_text(answer):
        raise ValueError(f"{source_label} answer 不能使用“见解析”或“见参考立意”这类占位文本")

    answered_indexes: list[int] = []
    missing_indexes: list[int] = []
    for index, item in enumerate(sub_questions):
        sub_answer = str(item.get("answer") or "").strip()
        if _is_placeholder_answer_text(sub_answer):
            raise ValueError(
                f"{source_label} {_build_sub_question_path(index)}.answer 不能使用“见解析”或“见参考立意”这类占位文本"
            )
        if sub_answer:
            answered_indexes.append(index)
        else:
            missing_indexes.append(index)

    if len(sub_questions) >= 2:
        if answer:
            raise ValueError(f"{source_label} 多小问主观题答案必须写入 subQuestions.answer，根级 answer 必须为空")
        if not answered_indexes:
            raise ValueError(f"{source_label} 多小问主观题必须为每个小问填写 subQuestions.answer")
        if missing_indexes:
            first_missing = missing_indexes[0]
            raise ValueError(f"{source_label} {_build_sub_question_path(first_missing)}.answer 不能为空")
        return

    if answered_indexes:
        first_answered = answered_indexes[0]
        raise ValueError(f"{source_label} 单题主观题答案必须写入 answer，{_build_sub_question_path(first_answered)}.answer 必须为空")
    if not answer:
        raise ValueError(f"{source_label} 单题主观题必须填写 answer")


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
    except Exception:
        try:
            return derive_question_type_semantics_from_config(
                exam_code=exam_code,
                section_code=section,
                answer_type=answer_type,
                question_type_code=question_type,
            )
        except ValueError as exc:
            raise ValueError(f"{source_label} {exc}") from exc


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
    if not stem_text:
        raise ValueError(f"{source_label} 必须包含题干")

    point_ids = require_canonical_syllabus_point_ids(
        exam_code=exam_code,
        section_code=section,
        point_ids=data.get("pointIds") or [],
    )
    if not point_ids:
        raise ValueError(f"{source_label} pointIds 不能为空")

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
    elif answer_type_uses_formula_submission(answer_type):
        answer = ""
        sub_questions = []
        if str(data.get("answer") or "").strip():
            raise ValueError(f"{source_label} blank 填空题 answer 必须为空")
        if data.get("subQuestions") not in (None, "", []):
            raise ValueError(f"{source_label} blank 填空题 subQuestions 必须为空")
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

    _validate_formula_fields(
        source_label=source_label,
        stem_text=stem_text,
        analysis_text=analysis_text,
        options=options,
        sub_questions=sub_questions,
        grading_rubric=grading_rubric,
        answer_type=answer_type,
    )
    if not answer_type_uses_option_selection(answer_type) and not answer_type_uses_formula_submission(answer_type):
        _validate_subjective_answer_fields(
            source_label=source_label,
            answer=answer,
            sub_questions=sub_questions,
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
