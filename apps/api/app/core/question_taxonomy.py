from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import settings


def _normalize_token(value: object) -> str:
    return str(value or "").strip().lower()


@dataclass(frozen=True)
class QuestionTaxonomyDefinition:
    code: str
    ui_type: str
    default_scorer_key: str
    default_result_view_key: str
    default_rubric_template_key: str
    default_rubric_version: str
    rubric_required: bool


def _load_question_taxonomy_document(config_path: Path) -> dict:
    raw = config_path.read_text(encoding="utf-8")
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise ValueError("question taxonomy root must be an object")
    return document


def _normalize_definition(input_value: object) -> QuestionTaxonomyDefinition:
    source = input_value if isinstance(input_value, dict) else {}
    code = _normalize_token(source.get("code"))
    ui_type = _normalize_token(source.get("uiType"))
    if not code or ui_type not in {"choice", "subjective", "blank"}:
        raise ValueError(f"invalid question taxonomy definition: {code or '<empty>'}")
    return QuestionTaxonomyDefinition(
        code=code,
        ui_type=ui_type,
        default_scorer_key=str(source.get("defaultScorerKey") or "").strip(),
        default_result_view_key=str(source.get("defaultResultViewKey") or "").strip(),
        default_rubric_template_key=str(source.get("defaultRubricTemplateKey") or "").strip(),
        default_rubric_version=str(source.get("defaultRubricVersion") or "").strip(),
        rubric_required=bool(source.get("rubricRequired")),
    )


@lru_cache(maxsize=1)
def load_question_taxonomy_definitions() -> tuple[QuestionTaxonomyDefinition, ...]:
    config_path = Path(settings.question_taxonomy_path).resolve()
    document = _load_question_taxonomy_document(config_path)
    definitions = tuple(
        _normalize_definition(item) for item in (document.get("definitions") or [])
    )
    if not definitions:
        raise ValueError("question taxonomy config must define at least one question type")
    return definitions


@lru_cache(maxsize=1)
def get_question_taxonomy_definition_map() -> dict[str, QuestionTaxonomyDefinition]:
    return {definition.code: definition for definition in load_question_taxonomy_definitions()}


def get_question_taxonomy_definition(question_type_code: str) -> QuestionTaxonomyDefinition | None:
    return get_question_taxonomy_definition_map().get(_normalize_token(question_type_code))


def require_question_taxonomy_definition(question_type_code: str) -> QuestionTaxonomyDefinition:
    definition = get_question_taxonomy_definition(question_type_code)
    if definition is None:
        raise ValueError(f"question taxonomy 不存在：{_normalize_token(question_type_code) or '<empty>'}")
    return definition
