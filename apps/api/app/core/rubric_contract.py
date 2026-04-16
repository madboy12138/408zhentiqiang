from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from app.core.config import settings


def _normalize_token(value: object) -> str:
    return str(value or "").strip()


def _load_rubric_contract_document(config_path: Path) -> dict:
    raw = config_path.read_text(encoding="utf-8")
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise ValueError("rubric contract root must be an object")
    return document


@lru_cache(maxsize=1)
def load_rubric_contract_document() -> dict:
    config_path = Path(settings.rubric_contract_path).resolve()
    return _load_rubric_contract_document(config_path)


STRICTNESS_SET = frozenset(
    _normalize_token(item)
    for item in (load_rubric_contract_document().get("strictness") or [])
    if _normalize_token(item)
)
RUBRIC_STATUS_SET = frozenset(
    _normalize_token(item)
    for item in (load_rubric_contract_document().get("status") or [])
    if _normalize_token(item)
)
PARTIAL_POLICY_SET = frozenset(
    _normalize_token(item)
    for item in (load_rubric_contract_document().get("partialPolicies") or [])
    if _normalize_token(item)
)

SUBJECTIVE_RUBRIC_TEMPLATE_KEY = _normalize_token(load_rubric_contract_document().get("generic", {}).get("templateKey"))
SUBJECTIVE_RUBRIC_TEMPLATE_VERSION = _normalize_token(load_rubric_contract_document().get("generic", {}).get("templateVersion"))
ESSAY_RUBRIC_TEMPLATE_KEY = _normalize_token(load_rubric_contract_document().get("essay", {}).get("templateKey"))
ESSAY_RUBRIC_TEMPLATE_VERSION = _normalize_token(load_rubric_contract_document().get("essay", {}).get("templateVersion"))
BLANK_RUBRIC_TEMPLATE_KEY = _normalize_token(load_rubric_contract_document().get("blank", {}).get("templateKey"))
BLANK_RUBRIC_TEMPLATE_VERSION = _normalize_token(load_rubric_contract_document().get("blank", {}).get("templateVersion"))
ESSAY_DIMENSIONS = tuple(
    {
        "key": _normalize_token(item.get("key")),
        "label": _normalize_token(item.get("label")),
        "maxScore": int(item.get("maxScore") or 0),
    }
    for item in (load_rubric_contract_document().get("essay", {}).get("dimensions") or [])
    if isinstance(item, dict) and _normalize_token(item.get("key"))
)


def list_rubric_template_definitions() -> list[dict]:
    templates = load_rubric_contract_document().get("templates") or []
    return [dict(item) for item in templates if isinstance(item, dict)]
