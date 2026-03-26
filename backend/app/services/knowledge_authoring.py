"""知识点讲解场景下的 Markdown / 数据库转换与解析工具。"""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import KnowledgeGuide

SUBJECT_SET = {"ds", "co", "os", "cn"}
KIND_SET = {"subject", "chapter", "point"}
POINT_ID_RE = re.compile(r"^(?P<subject>[A-Za-z]{2})-(?P<chapter>[A-Za-z0-9]+)-(?P<point>[A-Za-z0-9]+)$")
CHAPTER_ID_RE = re.compile(r"^(?P<subject>[a-z]{2})-chapter-(?P<chapter>[A-Za-z0-9_-]+)$")
backend_root = Path(__file__).resolve().parents[2]
DEFAULT_GUIDE_SOURCE_ROOT = backend_root.parent / "my-vue-app" / "content" / "guides"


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


def parse_point_target(point_id: str) -> tuple[str, str]:
    match = POINT_ID_RE.match(str(point_id or "").strip())
    if not match:
        raise ValueError("pointId 必须是类似 DS-1-1 的合法考点编号")
    return match.group("subject").lower(), match.group("chapter")


def normalize_guide_target(
    *,
    kind: str,
    subject: str,
    chapter_number: str = "",
    point_id: str = "",
    source_label: str,
) -> tuple[str, str]:
    normalized_kind = str(kind or "").strip().lower()
    normalized_subject = str(subject or "").strip().lower()
    normalized_chapter = str(chapter_number or "").strip()
    normalized_point = str(point_id or "").strip()

    if normalized_kind not in KIND_SET:
        raise ValueError(f"{source_label} kind 必须是 subject/chapter/point")
    if normalized_subject not in SUBJECT_SET:
        raise ValueError(f"{source_label} subject 必须是 ds/co/os/cn")

    if normalized_kind == "subject":
        return "", ""

    if normalized_kind == "chapter":
        if not normalized_chapter:
            raise ValueError(f"{source_label} chapterNumber 不能为空")
        return normalized_chapter, ""

    if not normalized_point:
        raise ValueError(f"{source_label} pointId 不能为空")

    point_subject, derived_chapter = parse_point_target(normalized_point)
    if point_subject != normalized_subject:
        raise ValueError(f"{source_label} pointId 与 subject 不一致")
    if normalized_chapter and normalized_chapter != derived_chapter:
        raise ValueError(f"{source_label} chapterNumber 与 pointId 推导结果不一致")
    return derived_chapter, normalized_point


def build_guide_row_from_source(data: dict, *, body: str, source_label: str) -> dict:
    title = str(data.get("title") or "").strip()
    summary = str(data.get("summary") or "").strip()
    content_markdown = normalize_line_endings(body).strip()
    kind = str(data.get("kind") or "").strip().lower()
    subject = str(data.get("subject") or "").strip().lower()
    chapter_number, point_id = normalize_guide_target(
        kind=kind,
        subject=subject,
        chapter_number=str(data.get("chapterNumber") or data.get("chapter_number") or "").strip(),
        point_id=str(data.get("pointId") or data.get("point_id") or "").strip(),
        source_label=source_label,
    )

    if not title:
        raise ValueError(f"{source_label} title 不能为空")
    if not content_markdown:
        raise ValueError(f"{source_label} 正文不能为空")

    return {
        "kind": kind,
        "subject": subject,
        "chapter_number": chapter_number,
        "point_id": point_id,
        "title": title,
        "summary": summary,
        "content_markdown": content_markdown,
    }


def validate_and_transform_payload(payload: dict) -> dict:
    return build_guide_row_from_source(
        {
            "kind": payload.get("kind"),
            "subject": payload.get("subject"),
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
        "kind": row["kind"],
        "subject": row["subject"],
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
        validated["kind"] != row["kind"]
        or validated["subject"] != row["subject"]
        or validated["chapter_number"] != row["chapter_number"]
        or validated["point_id"] != row["point_id"]
    ):
        raise ValueError("生成的 Markdown 与原始讲解目标不一致")
    return markdown


def get_guide_source_path(
    kind: str,
    subject: str,
    *,
    chapter_number: str = "",
    point_id: str = "",
    source_root: Path | None = None,
) -> Path:
    root = (source_root or DEFAULT_GUIDE_SOURCE_ROOT).resolve()
    normalized_kind = str(kind or "").strip().lower()
    normalized_subject = str(subject or "").strip().lower()

    if normalized_kind == "subject":
        return root / normalized_subject / "index.md"
    if normalized_kind == "chapter":
        return root / normalized_subject / "chapters" / f"{chapter_number}.md"
    if normalized_kind == "point":
        return root / normalized_subject / "points" / f"{point_id}.md"
    raise ValueError("未知的讲解层级")


def save_guide_markdown(
    row: dict,
    *,
    overwrite: bool = True,
    source_root: Path | None = None,
) -> tuple[Path, str]:
    file_path = get_guide_source_path(
        row["kind"],
        row["subject"],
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
        "kind": guide.kind,
        "subject": guide.subject,
        "chapter_number": guide.chapter_number or "",
        "point_id": guide.point_id or "",
        "title": guide.title,
        "summary": guide.summary or "",
        "content_markdown": guide.content_markdown,
    }


def serialize_guide_row(row: dict) -> dict:
    return {
        "guideUid": row.get("guide_uid") or row.get("guideUid") or "",
        "kind": row["kind"],
        "subject": row["subject"],
        "chapterNumber": row["chapter_number"],
        "pointId": row["point_id"],
        "title": row["title"],
        "summary": row["summary"],
        "contentMarkdown": row["content_markdown"],
    }


def find_guide_by_target(db: Session, *, kind: str, subject: str, chapter_number: str = "", point_id: str = "") -> KnowledgeGuide | None:
    return db.scalar(
        select(KnowledgeGuide).where(
            KnowledgeGuide.kind == kind,
            KnowledgeGuide.subject == subject,
            KnowledgeGuide.chapter_number == chapter_number,
            KnowledgeGuide.point_id == point_id,
        )
    )


def upsert_guide_row(db: Session, row: dict) -> tuple[str, KnowledgeGuide]:
    existing = find_guide_by_target(
        db,
        kind=row["kind"],
        subject=row["subject"],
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
            _, chapter_number = parse_point_target(normalized_point_id)
            return chapter_number
        except ValueError:
            return ""

    return ""


def resolve_guide_for_selection(
    db: Session,
    *,
    subject: str,
    chapter_id: str = "",
    point_id: str = "",
) -> dict:
    normalized_subject = str(subject or "").strip().lower()
    if normalized_subject not in SUBJECT_SET:
        raise ValueError("subject 必须是 ds/co/os/cn")

    requested_point_id = str(point_id or "").strip()
    requested_chapter_id = str(chapter_id or "").strip()
    attempted_kinds: list[str] = []

    if requested_point_id:
        attempted_kinds.append("point")
        point_guide = db.scalar(select(KnowledgeGuide).where(KnowledgeGuide.kind == "point", KnowledgeGuide.point_id == requested_point_id))
        if point_guide:
            return {
                "guide": serialize_guide_row(build_guide_row_from_model(point_guide)),
                "resolvedKind": "point",
                "hasExactMatch": True,
                "fallbackTrail": attempted_kinds,
            }

        chapter_number = resolve_chapter_number(chapter_id=requested_chapter_id, point_id=requested_point_id)
        if chapter_number:
            attempted_kinds.append("chapter")
            chapter_guide = find_guide_by_target(
                db,
                kind="chapter",
                subject=normalized_subject,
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
        subject_guide = find_guide_by_target(db, kind="subject", subject=normalized_subject, chapter_number="", point_id="")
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
                kind="chapter",
                subject=normalized_subject,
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
        subject_guide = find_guide_by_target(db, kind="subject", subject=normalized_subject, chapter_number="", point_id="")
        return {
            "guide": serialize_guide_row(build_guide_row_from_model(subject_guide)) if subject_guide else None,
            "resolvedKind": "subject" if subject_guide else "",
            "hasExactMatch": False,
            "fallbackTrail": attempted_kinds,
        }

    attempted_kinds.append("subject")
    subject_guide = find_guide_by_target(db, kind="subject", subject=normalized_subject, chapter_number="", point_id="")
    return {
        "guide": serialize_guide_row(build_guide_row_from_model(subject_guide)) if subject_guide else None,
        "resolvedKind": "subject" if subject_guide else "",
        "hasExactMatch": bool(subject_guide),
        "fallbackTrail": attempted_kinds,
    }
