from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import settings


def _normalize_token(value: object) -> str:
    return str(value or "").strip()


@dataclass(frozen=True)
class ExamSectionDefinition:
    code: str
    label: str
    order: int
    knowledge_taxonomy_key: str


@dataclass(frozen=True)
class ExamQuestionTypeDefinition:
    code: str
    label: str
    allowed_answer_types: tuple[str, ...]
    allowed_sections: tuple[str, ...]


@dataclass(frozen=True)
class ExamDefinition:
    code: str
    name: str
    standard_duration_minutes: int
    total_score: int
    sections: tuple[ExamSectionDefinition, ...]
    question_types: tuple[ExamQuestionTypeDefinition, ...]
    duration_policy: dict


def _load_exam_config_document(config_path: Path) -> dict:
    raw = config_path.read_text(encoding="utf-8")
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise ValueError("exam config root must be an object")
    return document


def _normalize_section(exam_code: str, section_input: object) -> ExamSectionDefinition:
    source = section_input if isinstance(section_input, dict) else {}
    code = _normalize_token(source.get("code"))
    label = _normalize_token(source.get("label"))
    order = int(source.get("order") or 0)
    knowledge_taxonomy_key = _normalize_token(source.get("knowledgeTaxonomyKey"))
    if not code or not label:
        raise ValueError(f"exam {exam_code} has invalid section config")
    return ExamSectionDefinition(
        code=code,
        label=label,
        order=order,
        knowledge_taxonomy_key=knowledge_taxonomy_key,
    )


def _normalize_question_type(exam_code: str, question_type_input: object) -> ExamQuestionTypeDefinition:
    source = question_type_input if isinstance(question_type_input, dict) else {}
    code = _normalize_token(source.get("code"))
    label = _normalize_token(source.get("label"))
    if not code or not label:
        raise ValueError(f"exam {exam_code} has invalid questionType config")
    allowed_answer_types = tuple(
        item for item in (_normalize_token(item) for item in (source.get("allowedAnswerTypes") or [])) if item
    )
    allowed_sections = tuple(
        item for item in (_normalize_token(item) for item in (source.get("allowedSections") or [])) if item
    )
    return ExamQuestionTypeDefinition(
        code=code,
        label=label,
        allowed_answer_types=allowed_answer_types,
        allowed_sections=allowed_sections,
    )


def _normalize_exam_definition(exam_input: object) -> ExamDefinition:
    source = exam_input if isinstance(exam_input, dict) else {}
    code = _normalize_token(source.get("code"))
    name = _normalize_token(source.get("name"))
    standard_duration_minutes = int(source.get("standardDurationMinutes") or 0)
    total_score = int(source.get("totalScore") or 0)
    if not code or not name:
        raise ValueError("exam config item must define code and name")
    if standard_duration_minutes <= 0:
        raise ValueError(f"exam {code} must define a positive standardDurationMinutes")
    if total_score <= 0:
        raise ValueError(f"exam {code} must define a positive totalScore")

    sections = tuple(
        sorted(
            (_normalize_section(code, section) for section in (source.get("sections") or [])),
            key=lambda item: (item.order, item.code),
        )
    )
    question_types = tuple(
        _normalize_question_type(code, question_type) for question_type in (source.get("questionTypes") or [])
    )
    if not sections:
        raise ValueError(f"exam {code} must define at least one section")
    if not question_types:
        raise ValueError(f"exam {code} must define at least one questionType")

    return ExamDefinition(
        code=code,
        name=name,
        standard_duration_minutes=standard_duration_minutes,
        total_score=total_score,
        sections=sections,
        question_types=question_types,
        duration_policy=dict(source.get("durationPolicy") or {}),
    )


@lru_cache(maxsize=1)
def load_exam_definitions() -> tuple[ExamDefinition, ...]:
    config_path = Path(settings.exam_config_path).resolve()
    document = _load_exam_config_document(config_path)
    exams = tuple(_normalize_exam_definition(item) for item in (document.get("exams") or []))
    if not exams:
        raise ValueError("exam config must define at least one exam")
    return exams


@lru_cache(maxsize=1)
def get_exam_definition_map() -> dict[str, ExamDefinition]:
    return {definition.code: definition for definition in load_exam_definitions()}


def list_exam_definitions() -> tuple[ExamDefinition, ...]:
    return load_exam_definitions()


def get_exam_definition(exam_code: str) -> ExamDefinition | None:
    return get_exam_definition_map().get(_normalize_token(exam_code))


def get_exam_section_definition(exam_code: str, section_code: str) -> ExamSectionDefinition | None:
    normalized_section_code = _normalize_token(section_code)
    definition = get_exam_definition(exam_code)
    if definition is None:
        return None
    return next((section for section in definition.sections if section.code == normalized_section_code), None)


def get_exam_question_type_definition(exam_code: str, question_type_code: str) -> ExamQuestionTypeDefinition | None:
    normalized_question_type_code = _normalize_token(question_type_code)
    definition = get_exam_definition(exam_code)
    if definition is None:
        return None
    return next(
        (question_type for question_type in definition.question_types if question_type.code == normalized_question_type_code),
        None,
    )


def require_exam_definition(exam_code: str) -> ExamDefinition:
    definition = get_exam_definition(exam_code)
    if definition is None:
        raise ValueError(f"未知考试代码：{_normalize_token(exam_code) or '<empty>'}")
    return definition


def is_valid_exam_code(exam_code: str) -> bool:
    return get_exam_definition(exam_code) is not None
