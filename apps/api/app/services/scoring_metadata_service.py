from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exam_config import (
    get_exam_definition,
    get_exam_section_definition,
    list_exam_definitions,
)
from app.core.question_taxonomy import require_question_taxonomy_definition
from app.core.rubric_contract import (
    BLANK_RUBRIC_TEMPLATE_KEY,
    BLANK_RUBRIC_TEMPLATE_VERSION,
    ESSAY_RUBRIC_TEMPLATE_KEY,
    ESSAY_RUBRIC_TEMPLATE_VERSION,
    SUBJECTIVE_RUBRIC_TEMPLATE_KEY,
    SUBJECTIVE_RUBRIC_TEMPLATE_VERSION,
    list_rubric_template_definitions,
)
from app.models import ExamQuestionTypeBinding, QuestionTypeDefinition, RubricTemplate


def _normalize_token(value: object) -> str:
    return str(value or "").strip()


def _normalize_answer_types(values: Iterable[object]) -> list[str]:
    seen: set[str] = set()
    normalized: list[str] = []
    for value in values:
        token = _normalize_token(value)
        if not token or token in seen:
            continue
        seen.add(token)
        normalized.append(token)
    return normalized


def default_scorer_key_for_question_type(*, question_type_code: str, allowed_answer_types: Iterable[object]) -> str:
    del allowed_answer_types
    taxonomy_definition = require_question_taxonomy_definition(question_type_code)
    return taxonomy_definition.default_scorer_key


def default_result_view_key_for_question_type(*, question_type_code: str, allowed_answer_types: Iterable[object]) -> str:
    del allowed_answer_types
    taxonomy_definition = require_question_taxonomy_definition(question_type_code)
    return taxonomy_definition.default_result_view_key


def default_rubric_template_key_for_question_type(*, question_type_code: str, allowed_answer_types: Iterable[object]) -> str:
    del allowed_answer_types
    taxonomy_definition = require_question_taxonomy_definition(question_type_code)
    return taxonomy_definition.default_rubric_template_key


def _build_default_question_type_rows() -> list[dict]:
    rows: list[dict] = []
    seen_codes: set[str] = set()
    for exam in list_exam_definitions():
        for question_type in exam.question_types:
            if question_type.code in seen_codes:
                continue
            seen_codes.add(question_type.code)
            taxonomy_definition = require_question_taxonomy_definition(question_type.code)
            allowed_answer_types = _normalize_answer_types(question_type.allowed_answer_types)
            rows.append(
                {
                    "code": question_type.code,
                    "label": question_type.label,
                    "allowed_answer_types": allowed_answer_types,
                    "default_scorer_key": default_scorer_key_for_question_type(
                        question_type_code=question_type.code,
                        allowed_answer_types=allowed_answer_types,
                    ),
                    "default_result_view_key": default_result_view_key_for_question_type(
                        question_type_code=question_type.code,
                        allowed_answer_types=allowed_answer_types,
                    ),
                    "rubric_required": taxonomy_definition.rubric_required,
                    "extension_schema": {
                        "kind": "essay" if question_type.code == "essay" else "blank_formula" if question_type.code == "blank" else "generic",
                        "resultContract": "v1",
                        "uiType": taxonomy_definition.ui_type,
                    },
                }
            )
    return rows


def _build_default_rubric_templates() -> list[dict]:
    return [
        {
            "template_key": str(item.get("templateKey") or "").strip(),
            "version": str(item.get("version") or "").strip(),
            "label": str(item.get("label") or "").strip(),
            "status": str(item.get("status") or "").strip(),
            "base_schema": dict(item.get("baseSchema") or {}),
            "extension_schema": dict(item.get("extensionSchema") or {}),
        }
        for item in list_rubric_template_definitions()
    ]


def _build_default_bindings() -> list[dict]:
    rows: list[dict] = []
    for exam in list_exam_definitions():
        for question_type in exam.question_types:
            allowed_answer_types = _normalize_answer_types(question_type.allowed_answer_types)
            rubric_template_key = default_rubric_template_key_for_question_type(
                question_type_code=question_type.code,
                allowed_answer_types=allowed_answer_types,
            )
            for section_code in question_type.allowed_sections:
                rows.append(
                    {
                        "exam_code": exam.code,
                        "section_code": section_code,
                        "question_type_code": question_type.code,
                        "scorer_key": default_scorer_key_for_question_type(
                            question_type_code=question_type.code,
                            allowed_answer_types=allowed_answer_types,
                        ),
                        "rubric_template_key": rubric_template_key,
                        "rubric_template_version": "v1" if rubric_template_key else "",
                        "result_view_key": default_result_view_key_for_question_type(
                            question_type_code=question_type.code,
                            allowed_answer_types=allowed_answer_types,
                        ),
                        "overrides": {},
                    }
                )
    return rows


def ensure_scoring_metadata_seeded(db: Session) -> None:
    existing_question_types = set(db.scalars(select(QuestionTypeDefinition.code)).all())
    for row in _build_default_question_type_rows():
        if row["code"] in existing_question_types:
            continue
        db.add(QuestionTypeDefinition(**row))

    existing_templates = {
        (item.template_key, item.version) for item in db.scalars(select(RubricTemplate)).all()
    }
    for row in _build_default_rubric_templates():
        if (row["template_key"], row["version"]) in existing_templates:
            continue
        db.add(RubricTemplate(**row))

    existing_bindings = {
        (item.exam_code, item.section_code, item.question_type_code)
        for item in db.scalars(select(ExamQuestionTypeBinding)).all()
    }
    for row in _build_default_bindings():
        binding_key = (row["exam_code"], row["section_code"], row["question_type_code"])
        if binding_key in existing_bindings:
            continue
        db.add(ExamQuestionTypeBinding(**row))

    db.flush()


def _get_question_type_definition_without_seed(
    db: Session,
    *,
    question_type_code: str,
) -> QuestionTypeDefinition | None:
    normalized_question_type_code = _normalize_token(question_type_code)
    if not normalized_question_type_code:
        return None
    return db.scalar(
        select(QuestionTypeDefinition).where(
            QuestionTypeDefinition.code == normalized_question_type_code,
            QuestionTypeDefinition.is_active.is_(True),
        )
    )


def _get_rubric_template_without_seed(
    db: Session,
    *,
    template_key: str,
    version: str,
) -> RubricTemplate | None:
    normalized_template_key = _normalize_token(template_key)
    normalized_version = _normalize_token(version)
    if not normalized_template_key or not normalized_version:
        return None
    return db.scalar(
        select(RubricTemplate).where(
            RubricTemplate.template_key == normalized_template_key,
            RubricTemplate.version == normalized_version,
            RubricTemplate.is_active.is_(True),
        )
    )


def _get_exam_question_type_binding_without_seed(
    db: Session,
    *,
    exam_code: str,
    section_code: str,
    question_type_code: str,
) -> ExamQuestionTypeBinding | None:
    normalized_exam_code = _normalize_token(exam_code)
    normalized_section_code = _normalize_token(section_code)
    normalized_question_type_code = _normalize_token(question_type_code)
    if not (normalized_exam_code and normalized_section_code and normalized_question_type_code):
        return None
    return db.scalar(
        select(ExamQuestionTypeBinding).where(
            ExamQuestionTypeBinding.exam_code == normalized_exam_code,
            ExamQuestionTypeBinding.section_code == normalized_section_code,
            ExamQuestionTypeBinding.question_type_code == normalized_question_type_code,
            ExamQuestionTypeBinding.is_active.is_(True),
        )
    )


def get_question_type_definition(db: Session, question_type_code: str) -> QuestionTypeDefinition | None:
    ensure_scoring_metadata_seeded(db)
    return _get_question_type_definition_without_seed(db, question_type_code=question_type_code)


def get_rubric_template(
    db: Session,
    *,
    template_key: str,
    version: str,
) -> RubricTemplate | None:
    ensure_scoring_metadata_seeded(db)
    return _get_rubric_template_without_seed(db, template_key=template_key, version=version)


def get_exam_question_type_binding(
    db: Session,
    *,
    exam_code: str,
    section_code: str,
    question_type_code: str,
) -> ExamQuestionTypeBinding | None:
    ensure_scoring_metadata_seeded(db)
    return _get_exam_question_type_binding_without_seed(
        db,
        exam_code=exam_code,
        section_code=section_code,
        question_type_code=question_type_code,
    )


def serialize_question_type_metadata(
    definition: QuestionTypeDefinition,
    *,
    binding: ExamQuestionTypeBinding | None = None,
) -> dict:
    return {
        "code": definition.code,
        "label": definition.label,
        "allowedAnswerTypes": list(definition.allowed_answer_types or []),
        "defaultScorerKey": definition.default_scorer_key,
        "defaultResultViewKey": definition.default_result_view_key,
        "rubricRequired": bool(definition.rubric_required),
        "extensionSchema": dict(definition.extension_schema or {}),
        "uiType": str((definition.extension_schema or {}).get("uiType") or "").strip(),
        "scorerKey": binding.scorer_key if binding else definition.default_scorer_key,
        "rubricTemplateKey": binding.rubric_template_key if binding else "",
        "rubricVersion": binding.rubric_template_version if binding else "",
        "resultViewKey": binding.result_view_key if binding else definition.default_result_view_key,
    }


def list_exam_question_type_metadata(db: Session, *, exam_code: str, section_code: str | None = None) -> list[dict]:
    ensure_scoring_metadata_seeded(db)
    definition = get_exam_definition(exam_code)
    if definition is None:
        raise ValueError(f"未知考试代码：{_normalize_token(exam_code) or '<empty>'}")

    bindings = db.scalars(
        select(ExamQuestionTypeBinding).where(
            ExamQuestionTypeBinding.exam_code == definition.code,
            ExamQuestionTypeBinding.is_active.is_(True),
        )
    ).all()
    definition_map = {
        item.code: item
        for item in db.scalars(
            select(QuestionTypeDefinition).where(QuestionTypeDefinition.is_active.is_(True))
        ).all()
    }

    metadata_items: list[dict] = []
    normalized_section_code = _normalize_token(section_code)
    for binding in bindings:
        if normalized_section_code and binding.section_code != normalized_section_code:
            continue
        question_type_definition = definition_map.get(binding.question_type_code)
        if question_type_definition is None:
            continue
        section_definition = get_exam_section_definition(definition.code, binding.section_code)
        metadata_items.append(
            {
                "examCode": definition.code,
                "examName": definition.name,
                "sectionCode": binding.section_code,
                "sectionLabel": section_definition.label if section_definition else binding.section_code,
                **serialize_question_type_metadata(question_type_definition, binding=binding),
            }
        )

    metadata_items.sort(key=lambda item: (item["sectionCode"], item["code"]))
    return metadata_items


def resolve_question_type_semantics(
    db: Session,
    *,
    exam_code: str,
    section_code: str,
    answer_type: str,
    question_type_code: str,
) -> dict:
    exam_definition = get_exam_definition(exam_code)
    if exam_definition is None:
        raise ValueError(f"未知考试代码：{_normalize_token(exam_code) or '<empty>'}")
    section_definition = get_exam_section_definition(exam_definition.code, section_code)
    if section_definition is None:
        raise ValueError(f"section 不属于考试 {exam_definition.code}")

    fallback_semantics = derive_question_type_semantics_from_config(
        exam_code=exam_code,
        section_code=section_code,
        answer_type=answer_type,
        question_type_code=question_type_code,
    )

    question_type_definition = _get_question_type_definition_without_seed(db, question_type_code=question_type_code)
    if question_type_definition is None:
        return fallback_semantics

    normalized_answer_type = _normalize_token(answer_type)
    allowed_answer_types = _normalize_answer_types(question_type_definition.allowed_answer_types or [])
    if normalized_answer_type not in allowed_answer_types:
        raise ValueError("answerType 与 questionType 不匹配")

    binding = _get_exam_question_type_binding_without_seed(
        db,
        exam_code=exam_definition.code,
        section_code=section_definition.code,
        question_type_code=question_type_definition.code,
    )
    if binding is None:
        return fallback_semantics

    rubric_template = None
    if binding.rubric_template_key and binding.rubric_template_version:
        rubric_template = _get_rubric_template_without_seed(
            db,
            template_key=binding.rubric_template_key,
            version=binding.rubric_template_version,
        )

    return {
        "examCode": exam_definition.code,
        "examName": exam_definition.name,
        "sectionCode": section_definition.code,
        "sectionLabel": section_definition.label,
        "questionTypeCode": question_type_definition.code,
        "questionTypeLabel": question_type_definition.label,
        "allowedAnswerTypes": allowed_answer_types,
        "uiType": str((question_type_definition.extension_schema or {}).get("uiType") or "").strip(),
        "scorerKey": binding.scorer_key,
        "rubricTemplateKey": binding.rubric_template_key,
        "rubricVersion": binding.rubric_template_version,
        "resultViewKey": binding.result_view_key or question_type_definition.default_result_view_key,
        "rubricRequired": bool(question_type_definition.rubric_required),
        "template": rubric_template,
        "extensionSchema": dict(question_type_definition.extension_schema or {}),
    }


def derive_question_type_semantics_from_config(
    *,
    exam_code: str,
    section_code: str,
    answer_type: str,
    question_type_code: str,
) -> dict:
    exam_definition = get_exam_definition(exam_code)
    if exam_definition is None:
        raise ValueError(f"未知考试代码：{_normalize_token(exam_code) or '<empty>'}")
    section_definition = get_exam_section_definition(exam_definition.code, section_code)
    if section_definition is None:
        raise ValueError(f"section 不属于考试 {exam_definition.code}")
    question_type_definition = next(
        (item for item in exam_definition.question_types if item.code == _normalize_token(question_type_code)),
        None,
    )
    if question_type_definition is None:
        raise ValueError(f"questionType 不存在：{_normalize_token(question_type_code) or '<empty>'}")
    allowed_answer_types = _normalize_answer_types(question_type_definition.allowed_answer_types)
    normalized_answer_type = _normalize_token(answer_type)
    if normalized_answer_type not in allowed_answer_types:
        raise ValueError("answerType 与 questionType 不匹配")
    if _normalize_token(section_code) not in _normalize_answer_types(question_type_definition.allowed_sections):
        raise ValueError(f"section 与 questionType 不匹配：{section_code} / {question_type_code}")

    rubric_template_key = default_rubric_template_key_for_question_type(
        question_type_code=question_type_definition.code,
        allowed_answer_types=allowed_answer_types,
    )
    taxonomy_definition = require_question_taxonomy_definition(question_type_definition.code)
    return {
        "examCode": exam_definition.code,
        "examName": exam_definition.name,
        "sectionCode": section_definition.code,
        "sectionLabel": section_definition.label,
        "questionTypeCode": question_type_definition.code,
        "questionTypeLabel": question_type_definition.label,
        "allowedAnswerTypes": allowed_answer_types,
        "uiType": taxonomy_definition.ui_type,
        "scorerKey": default_scorer_key_for_question_type(
            question_type_code=question_type_definition.code,
            allowed_answer_types=allowed_answer_types,
        ),
        "rubricTemplateKey": rubric_template_key,
        "rubricVersion": (
            ESSAY_RUBRIC_TEMPLATE_VERSION
            if rubric_template_key == ESSAY_RUBRIC_TEMPLATE_KEY
            else SUBJECTIVE_RUBRIC_TEMPLATE_VERSION
            if rubric_template_key == SUBJECTIVE_RUBRIC_TEMPLATE_KEY
            else BLANK_RUBRIC_TEMPLATE_VERSION
            if rubric_template_key == BLANK_RUBRIC_TEMPLATE_KEY
            else ""
        ),
        "resultViewKey": default_result_view_key_for_question_type(
            question_type_code=question_type_definition.code,
            allowed_answer_types=allowed_answer_types,
        ),
        "rubricRequired": taxonomy_definition.rubric_required,
        "template": None,
        "extensionSchema": {
            "kind": "essay" if question_type_definition.code == "essay" else "blank_formula" if question_type_definition.code == "blank" else "generic",
            "resultContract": "v1",
            "uiType": taxonomy_definition.ui_type,
        },
    }
