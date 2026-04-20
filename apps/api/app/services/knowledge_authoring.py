"""知识点讲解场景下的 Markdown / 数据库转换与解析工具。"""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exam_config import require_exam_definition
from app.models import KnowledgeGuide

KIND_SET = {"subject", "chapter", "point"}
POINT_ID_RE = re.compile(
    r"^(?P<exam>[A-Za-z0-9]+)-(?P<section>[A-Za-z0-9]+)-(?P<chapter>[A-Za-z0-9_-]+)-(?P<point>[A-Za-z0-9_-]+)$"
)
CHAPTER_ID_RE = re.compile(r"^(?P<section>[A-Za-z0-9]+)-chapter-(?P<chapter>[A-Za-z0-9_-]+)$")
DEFAULT_GUIDE_SOURCE_ROOT = Path(settings.guide_content_root).resolve()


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


def parse_point_target(point_id: str) -> tuple[str, str, str]:
    match = POINT_ID_RE.match(str(point_id or "").strip())
    if not match:
        raise ValueError("pointId 必须是类似 408-DS-1-1 的合法考点编号")
    return match.group("exam"), match.group("section").lower(), match.group("chapter")


def normalize_guide_target(
    *,
    exam_code: str,
    kind: str,
    section: str,
    chapter_number: str = "",
    point_id: str = "",
    source_label: str,
) -> tuple[str, str]:
    normalized_exam_code = str(exam_code or "").strip()
    if not normalized_exam_code:
        raise ValueError(f"{source_label} examCode 不能为空")

    definition = require_exam_definition(normalized_exam_code)
    normalized_kind = str(kind or "").strip().lower()
    normalized_section = str(section or "").strip().lower()
    normalized_chapter = str(chapter_number or "").strip()
    normalized_point = str(point_id or "").strip()

    if normalized_kind not in KIND_SET:
        raise ValueError(f"{source_label} kind 必须是 subject/chapter/point")
    if not any(item.code == normalized_section for item in definition.sections):
        raise ValueError(f"{source_label} section 不属于考试 {normalized_exam_code}")

    if normalized_kind == "subject":
        return "", ""

    if normalized_kind == "chapter":
        if not normalized_chapter:
            raise ValueError(f"{source_label} chapterNumber 不能为空")
        return normalized_chapter, ""

    if not normalized_point:
        raise ValueError(f"{source_label} pointId 不能为空")

    point_exam_code, point_section, derived_chapter = parse_point_target(normalized_point)
    if point_exam_code != normalized_exam_code:
        raise ValueError(f"{source_label} pointId 与 examCode 不一致")
    if point_section != normalized_section:
        raise ValueError(f"{source_label} pointId 与 section 不一致")
    if normalized_chapter and normalized_chapter != derived_chapter:
        raise ValueError(f"{source_label} chapterNumber 与 pointId 推导结果不一致")
    return derived_chapter, normalized_point


def build_guide_row_from_source(data: dict, *, body: str, source_label: str) -> dict:
    exam_code = str(data.get("examCode") or "").strip()
    kind = str(data.get("kind") or "").strip().lower()
    section = str(data.get("section") or "").strip().lower()
    title = str(data.get("title") or "").strip()
    summary = str(data.get("summary") or "").strip()
    content_markdown = normalize_line_endings(body).strip()
    chapter_number, point_id = normalize_guide_target(
        exam_code=exam_code,
        kind=kind,
        section=section,
        chapter_number=str(data.get("chapterNumber") or "").strip(),
        point_id=str(data.get("pointId") or "").strip(),
        source_label=source_label,
    )

    if not title:
        raise ValueError(f"{source_label} title 不能为空")
    if not content_markdown:
        raise ValueError(f"{source_label} 正文不能为空")

    return {
        "exam_code": exam_code,
        "kind": kind,
        "section": section,
        "chapter_number": chapter_number,
        "point_id": point_id,
        "title": title,
        "summary": summary,
        "content_markdown": content_markdown,
    }


def validate_and_transform_payload(payload: dict) -> dict:
    return build_guide_row_from_source(
        {
            "examCode": payload.get("examCode"),
            "kind": payload.get("kind"),
            "section": payload.get("section"),
            "chapterNumber": payload.get("chapterNumber"),
            "pointId": payload.get("pointId"),
            "title": payload.get("title"),
            "summary": payload.get("summary"),
        },
        body=str(payload.get("contentMarkdown") or ""),
        source_label="讲解草稿",
    )


def validate_and_transform_file(file_path: Path) -> dict:
    raw_text = file_path.read_text(encoding="utf-8")
    data, body = parse_front_matter(raw_text, str(file_path))
    return build_guide_row_from_source(data, body=body, source_label=str(file_path))


def build_guide_markdown(row: dict) -> str:
    front_matter = {
        "examCode": row["exam_code"],
        "kind": row["kind"],
        "section": row["section"],
        "chapterNumber": row["chapter_number"],
        "pointId": row["point_id"],
        "title": row["title"],
        "summary": row["summary"],
    }
    yaml_text = yaml.safe_dump(
        front_matter,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
    ).strip()
    markdown = f"---\n{yaml_text}\n---\n\n{row['content_markdown'].strip()}\n"

    metadata, body = parse_front_matter(markdown, "生成的 Markdown")
    validated = build_guide_row_from_source(metadata, body=body, source_label="生成的 Markdown")
    if (
        validated["exam_code"] != row["exam_code"]
        or validated["kind"] != row["kind"]
        or validated["section"] != row["section"]
        or validated["chapter_number"] != row["chapter_number"]
        or validated["point_id"] != row["point_id"]
    ):
        raise ValueError("生成的 Markdown 与原始讲解目标不一致")
    return markdown


def get_guide_source_path(
    exam_code: str,
    kind: str,
    section: str,
    *,
    chapter_number: str = "",
    point_id: str = "",
    source_root: Path | None = None,
) -> Path:
    root = (source_root or DEFAULT_GUIDE_SOURCE_ROOT).resolve()
    normalized_exam_code = str(exam_code or "").strip()
    normalized_kind = str(kind or "").strip().lower()
    normalized_section = str(section or "").strip().lower()

    if normalized_kind == "subject":
        return root / normalized_exam_code / normalized_section / "index.md"
    if normalized_kind == "chapter":
        return root / normalized_exam_code / normalized_section / "chapters" / f"{chapter_number}.md"
    if normalized_kind == "point":
        return root / normalized_exam_code / normalized_section / "points" / f"{point_id}.md"
    raise ValueError("未知的讲解层级")


def save_guide_markdown(
    row: dict,
    *,
    overwrite: bool = True,
    source_root: Path | None = None,
) -> tuple[Path, str]:
    file_path = get_guide_source_path(
        row["exam_code"],
        row["kind"],
        row["section"],
        chapter_number=row["chapter_number"],
        point_id=row["point_id"],
        source_root=source_root,
    )
    if file_path.exists() and not overwrite:
        raise FileExistsError(f"{file_path} 已存在，请开启“覆盖同名源文件”后重试")

    markdown = build_guide_markdown(row)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(markdown, encoding="utf-8")
    return file_path, markdown


def build_guide_row_from_model(guide: KnowledgeGuide) -> dict:
    return {
        "guide_uid": guide.guide_uid,
        "exam_code": guide.exam_code,
        "kind": guide.kind,
        "section": guide.section,
        "chapter_number": guide.chapter_number or "",
        "point_id": guide.point_id or "",
        "title": guide.title,
        "summary": guide.summary or "",
        "content_markdown": guide.content_markdown,
    }


def serialize_guide_row(row: dict) -> dict:
    return {
        "guideUid": row.get("guide_uid") or row.get("guideUid") or "",
        "examCode": row.get("exam_code") or row.get("examCode") or "",
        "kind": row["kind"],
        "section": row["section"],
        "chapterNumber": row["chapter_number"],
        "pointId": row["point_id"],
        "title": row["title"],
        "summary": row["summary"],
        "contentMarkdown": row["content_markdown"],
    }


def find_guide_by_target(
    db: Session,
    *,
    exam_code: str,
    kind: str,
    section: str,
    chapter_number: str = "",
    point_id: str = "",
) -> KnowledgeGuide | None:
    return db.scalar(
        select(KnowledgeGuide).where(
            KnowledgeGuide.exam_code == exam_code,
            KnowledgeGuide.kind == kind,
            KnowledgeGuide.section == section,
            KnowledgeGuide.chapter_number == chapter_number,
            KnowledgeGuide.point_id == point_id,
        )
    )


def upsert_guide_row(db: Session, row: dict) -> tuple[str, KnowledgeGuide]:
    existing = find_guide_by_target(
        db,
        exam_code=row["exam_code"],
        kind=row["kind"],
        section=row["section"],
        chapter_number=row["chapter_number"],
        point_id=row["point_id"],
    )
    if existing:
        existing.title = row["title"]
        existing.summary = row["summary"]
        existing.content_markdown = row["content_markdown"]
        db.add(existing)
        db.flush()
        return "updated", existing

    guide = KnowledgeGuide(**row)
    db.add(guide)
    db.flush()
    return "inserted", guide


def resolve_chapter_number(*, chapter_id: str = "", point_id: str = "") -> str:
    normalized_chapter_id = str(chapter_id or "").strip()
    normalized_point_id = str(point_id or "").strip()

    if normalized_chapter_id:
        match = CHAPTER_ID_RE.match(normalized_chapter_id)
        if match:
            return match.group("chapter")

    if normalized_point_id:
        try:
            _, _, chapter_number = parse_point_target(normalized_point_id)
            return chapter_number
        except ValueError:
            return ""

    return ""


def resolve_guide_for_selection(
    db: Session,
    *,
    exam_code: str,
    section: str,
    chapter_id: str = "",
    point_id: str = "",
) -> dict:
    definition = require_exam_definition(exam_code)
    normalized_section = str(section or "").strip().lower()
    if not any(item.code == normalized_section for item in definition.sections):
        raise ValueError(f"section 不属于考试 {exam_code}")

    requested_point_id = str(point_id or "").strip()
    requested_chapter_id = str(chapter_id or "").strip()
    attempted_kinds: list[str] = []

    if requested_point_id:
        chapter_number = resolve_chapter_number(chapter_id=requested_chapter_id, point_id=requested_point_id)
        attempted_kinds.append("point")
        point_guide = find_guide_by_target(
            db,
            exam_code=exam_code,
            kind="point",
            section=normalized_section,
            chapter_number=chapter_number,
            point_id=requested_point_id,
        )
        if point_guide:
            return {
                "guide": serialize_guide_row(build_guide_row_from_model(point_guide)),
                "resolvedKind": "point",
                "hasExactMatch": True,
                "fallbackTrail": attempted_kinds,
            }

        if chapter_number:
            attempted_kinds.append("chapter")
            chapter_guide = find_guide_by_target(
                db,
                exam_code=exam_code,
                kind="chapter",
                section=normalized_section,
                chapter_number=chapter_number,
                point_id="",
            )
            if chapter_guide:
                return {
                    "guide": serialize_guide_row(build_guide_row_from_model(chapter_guide)),
                    "resolvedKind": "chapter",
                    "hasExactMatch": False,
                    "fallbackTrail": attempted_kinds,
                }

        attempted_kinds.append("subject")
        subject_guide = find_guide_by_target(
            db,
            exam_code=exam_code,
            kind="subject",
            section=normalized_section,
            chapter_number="",
            point_id="",
        )
        return {
            "guide": serialize_guide_row(build_guide_row_from_model(subject_guide)) if subject_guide else None,
            "resolvedKind": "subject" if subject_guide else "",
            "hasExactMatch": False,
            "fallbackTrail": attempted_kinds,
        }

    if requested_chapter_id:
        attempted_kinds.append("chapter")
        chapter_number = resolve_chapter_number(chapter_id=requested_chapter_id)
        chapter_guide = None
        if chapter_number:
            chapter_guide = find_guide_by_target(
                db,
                exam_code=exam_code,
                kind="chapter",
                section=normalized_section,
                chapter_number=chapter_number,
                point_id="",
            )
        if chapter_guide:
            return {
                "guide": serialize_guide_row(build_guide_row_from_model(chapter_guide)),
                "resolvedKind": "chapter",
                "hasExactMatch": True,
                "fallbackTrail": attempted_kinds,
            }

        attempted_kinds.append("subject")
        subject_guide = find_guide_by_target(
            db,
            exam_code=exam_code,
            kind="subject",
            section=normalized_section,
            chapter_number="",
            point_id="",
        )
        return {
            "guide": serialize_guide_row(build_guide_row_from_model(subject_guide)) if subject_guide else None,
            "resolvedKind": "subject" if subject_guide else "",
            "hasExactMatch": False,
            "fallbackTrail": attempted_kinds,
        }

    attempted_kinds.append("subject")
    subject_guide = find_guide_by_target(
        db,
        exam_code=exam_code,
        kind="subject",
        section=normalized_section,
        chapter_number="",
        point_id="",
    )
    return {
        "guide": serialize_guide_row(build_guide_row_from_model(subject_guide)) if subject_guide else None,
        "resolvedKind": "subject" if subject_guide else "",
        "hasExactMatch": bool(subject_guide),
        "fallbackTrail": attempted_kinds,
    }
