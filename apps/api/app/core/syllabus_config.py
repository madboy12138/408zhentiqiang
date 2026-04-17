from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import settings


CANONICAL_POINT_ID_RE = re.compile(r"^(?P<exam_code>\d{3})-(?P<rest>.+)$")


def _normalize_token(value: object) -> str:
    return str(value or "").strip()


@dataclass(frozen=True)
class SyllabusPointDefinition:
    canonical_id: str
    exam_code: str
    exam_name: str
    section_code: str
    section_label: str
    subject_code: str
    display_name: str
    chapter_number: str
    chapter_name: str
    point_number: str
    point_name: str
    legacy_ids: tuple[str, ...]
    search_aliases: tuple[str, ...]
    source_refs: tuple[str, ...]


@dataclass(frozen=True)
class SyllabusTaxonomyDefinition:
    key: str
    exam_code: str
    exam_name: str
    section_code: str
    section_label: str
    subject_code: str
    display_name: str
    legacy_taxonomy_keys: tuple[str, ...]
    search_aliases: tuple[str, ...]
    source_refs: tuple[str, ...]
    points: tuple[SyllabusPointDefinition, ...]


def _load_syllabus_document(config_path: Path) -> dict:
    raw = config_path.read_text(encoding="utf-8")
    document = json.loads(raw)
    if not isinstance(document, dict):
        raise ValueError("syllabus config root must be an object")
    return document


def _normalize_point(taxonomy: SyllabusTaxonomyDefinition, chapter: object, point: object) -> SyllabusPointDefinition:
    chapter_source = chapter if isinstance(chapter, dict) else {}
    point_source = point if isinstance(point, dict) else {}

    canonical_id = _normalize_token(point_source.get("id"))
    point_name = _normalize_token(point_source.get("name"))
    chapter_number = _normalize_token(chapter_source.get("number"))
    chapter_name = _normalize_token(chapter_source.get("name"))
    point_number = _normalize_token(point_source.get("pointNumber"))
    if not canonical_id or not point_name:
        raise ValueError(f"syllabus {taxonomy.key} has invalid point config")

    legacy_ids = tuple(
        item for item in (_normalize_token(item) for item in (point_source.get("legacyIds") or [])) if item
    )
    search_aliases = tuple(
        item for item in (_normalize_token(item) for item in (point_source.get("searchAliases") or [])) if item
    )
    source_refs = tuple(
        item for item in (_normalize_token(item) for item in (point_source.get("sourceRefs") or [])) if item
    )
    return SyllabusPointDefinition(
        canonical_id=canonical_id,
        exam_code=taxonomy.exam_code,
        exam_name=taxonomy.exam_name,
        section_code=taxonomy.section_code,
        section_label=taxonomy.section_label,
        subject_code=taxonomy.subject_code,
        display_name=taxonomy.display_name,
        chapter_number=chapter_number,
        chapter_name=chapter_name,
        point_number=point_number,
        point_name=point_name,
        legacy_ids=legacy_ids,
        search_aliases=search_aliases,
        source_refs=source_refs,
    )


def _normalize_taxonomy(taxonomy_input: object) -> SyllabusTaxonomyDefinition:
    source = taxonomy_input if isinstance(taxonomy_input, dict) else {}
    key = _normalize_token(source.get("key"))
    exam_code = _normalize_token(source.get("examCode"))
    exam_name = _normalize_token(source.get("examName"))
    section_code = _normalize_token(source.get("sectionCode"))
    section_label = _normalize_token(source.get("sectionLabel"))
    subject_code = _normalize_token(source.get("subjectCode"))
    display_name = _normalize_token(source.get("displayName"))
    if not key or not exam_code or not section_code or not section_label:
        raise ValueError("syllabus taxonomy must define key, examCode, sectionCode and sectionLabel")

    legacy_taxonomy_keys = tuple(
        item for item in (_normalize_token(item) for item in (source.get("legacyTaxonomyKeys") or [])) if item
    )
    search_aliases = tuple(
        item for item in (_normalize_token(item) for item in (source.get("searchAliases") or [])) if item
    )
    source_refs = tuple(
        item for item in (_normalize_token(item) for item in (source.get("sourceRefs") or [])) if item
    )

    point_definitions: list[SyllabusPointDefinition] = []
    for chapter in source.get("chapters") or []:
        chapter_source = chapter if isinstance(chapter, dict) else {}
        for point in chapter_source.get("points") or []:
            point_definitions.append(_normalize_point(
                SyllabusTaxonomyDefinition(
                    key=key,
                    exam_code=exam_code,
                    exam_name=exam_name,
                    section_code=section_code,
                    section_label=section_label,
                    subject_code=subject_code,
                    display_name=display_name,
                    legacy_taxonomy_keys=legacy_taxonomy_keys,
                    search_aliases=search_aliases,
                    source_refs=source_refs,
                    points=(),
                ),
                chapter_source,
                point,
            ))

    if not point_definitions:
        raise ValueError(f"syllabus taxonomy {key} must define at least one point")

    return SyllabusTaxonomyDefinition(
        key=key,
        exam_code=exam_code,
        exam_name=exam_name,
        section_code=section_code,
        section_label=section_label,
        subject_code=subject_code,
        display_name=display_name,
        legacy_taxonomy_keys=legacy_taxonomy_keys,
        search_aliases=search_aliases,
        source_refs=source_refs,
        points=tuple(point_definitions),
    )


@lru_cache(maxsize=1)
def load_syllabus_definitions() -> tuple[SyllabusTaxonomyDefinition, ...]:
    config_path = Path(settings.syllabus_config_path).resolve()
    document = _load_syllabus_document(config_path)
    taxonomies = tuple(_normalize_taxonomy(item) for item in (document.get("taxonomies") or []))
    if not taxonomies:
        raise ValueError("syllabus config must define at least one taxonomy")
    return taxonomies


@lru_cache(maxsize=1)
def get_syllabus_taxonomy_map() -> dict[tuple[str, str], SyllabusTaxonomyDefinition]:
    return {(taxonomy.exam_code, taxonomy.section_code): taxonomy for taxonomy in load_syllabus_definitions()}


@lru_cache(maxsize=1)
def get_syllabus_point_map() -> dict[str, SyllabusPointDefinition]:
    point_map: dict[str, SyllabusPointDefinition] = {}
    for taxonomy in load_syllabus_definitions():
        for point in taxonomy.points:
            if point.canonical_id in point_map:
                raise ValueError(f"duplicate canonical syllabus point id: {point.canonical_id}")
            point_map[point.canonical_id] = point
    return point_map


def list_syllabus_taxonomies() -> tuple[SyllabusTaxonomyDefinition, ...]:
    return load_syllabus_definitions()


def get_syllabus_taxonomy(exam_code: str, section_code: str) -> SyllabusTaxonomyDefinition | None:
    return get_syllabus_taxonomy_map().get((_normalize_token(exam_code), _normalize_token(section_code)))


def get_syllabus_point_definition(canonical_id: str) -> SyllabusPointDefinition | None:
    return get_syllabus_point_map().get(_normalize_token(canonical_id))


def _candidate_aliases(point: SyllabusPointDefinition) -> tuple[str, ...]:
    return (point.canonical_id, *point.legacy_ids)


def _suggest_canonical_point_id(taxonomy: SyllabusTaxonomyDefinition, point_id: str) -> str | None:
    for point in taxonomy.points:
        if point_id == point.canonical_id:
            return point.canonical_id
        if point_id in point.legacy_ids:
            return point.canonical_id

    if match := CANONICAL_POINT_ID_RE.match(point_id):
        suffix = match.group("rest")
        for point in taxonomy.points:
            if suffix == point.canonical_id or suffix in point.legacy_ids:
                return point.canonical_id

    return None


def resolve_syllabus_point_id(*, exam_code: str, section_code: str, point_id: object) -> str:
    normalized_exam_code = _normalize_token(exam_code)
    normalized_section_code = _normalize_token(section_code)
    normalized_point_id = _normalize_token(point_id)
    if not normalized_exam_code or not normalized_section_code:
        raise ValueError("examCode and section are required for syllabus point resolution")
    if not normalized_point_id:
        raise ValueError("pointId 不能为空")

    taxonomy = get_syllabus_taxonomy(normalized_exam_code, normalized_section_code)
    if taxonomy is None:
        raise ValueError(f"未找到 syllabus 配置：examCode={normalized_exam_code}, section={normalized_section_code}")

    suggested_point_id = _suggest_canonical_point_id(taxonomy, normalized_point_id)
    if suggested_point_id is not None:
        return suggested_point_id

    raise ValueError(
        f"pointId {normalized_point_id} 无法解析为 examCode={normalized_exam_code}, section={normalized_section_code} 的 canonical id"
    )


def require_canonical_syllabus_point_id(*, exam_code: str, section_code: str, point_id: object) -> str:
    normalized_exam_code = _normalize_token(exam_code)
    normalized_section_code = _normalize_token(section_code)
    normalized_point_id = _normalize_token(point_id)
    if not normalized_exam_code or not normalized_section_code:
        raise ValueError("examCode and section are required for syllabus point validation")
    if not normalized_point_id:
        raise ValueError("pointId 不能为空")

    taxonomy = get_syllabus_taxonomy(normalized_exam_code, normalized_section_code)
    if taxonomy is None:
        raise ValueError(f"未找到 syllabus 配置：examCode={normalized_exam_code}, section={normalized_section_code}")

    if normalized_point_id in {point.canonical_id for point in taxonomy.points}:
        return normalized_point_id

    suggested_point_id = _suggest_canonical_point_id(taxonomy, normalized_point_id)
    if suggested_point_id is not None:
        raise ValueError(
            f"pointId {normalized_point_id} 不是 canonical id，"
            f"请改用 {suggested_point_id}"
        )

    raise ValueError(
        f"pointId {normalized_point_id} 无法解析为 examCode={normalized_exam_code}, section={normalized_section_code} 的 canonical id"
    )


def resolve_syllabus_point_ids(*, exam_code: str, section_code: str, point_ids: object) -> list[str]:
    if isinstance(point_ids, str):
        tokens = re.split(r"[\s,，;；]+", point_ids)
    elif isinstance(point_ids, (list, tuple)):
        tokens = point_ids
    else:
        tokens = []

    normalized: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        resolved = resolve_syllabus_point_id(exam_code=exam_code, section_code=section_code, point_id=token)
        if resolved in seen:
            continue
        normalized.append(resolved)
        seen.add(resolved)
    return normalized


def require_canonical_syllabus_point_ids(*, exam_code: str, section_code: str, point_ids: object) -> list[str]:
    if isinstance(point_ids, str):
        tokens = re.split(r"[\s,，;；]+", point_ids)
    elif isinstance(point_ids, (list, tuple)):
        tokens = point_ids
    else:
        tokens = []

    normalized: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        resolved = require_canonical_syllabus_point_id(
            exam_code=exam_code,
            section_code=section_code,
            point_id=token,
        )
        if resolved in seen:
            continue
        normalized.append(resolved)
        seen.add(resolved)
    return normalized
