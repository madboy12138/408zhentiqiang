"""用户笔记服务。

按 `(user, examCode, pointId)` 维护一篇 Markdown 笔记，为专项训练页的"我的笔记"
第三 mode 提供读写接口。返回体使用 camelCase 与 `updatedAt` 毫秒时间戳，以便
前端复用统一的保存状态芯片显示。
"""

import re
import secrets
from datetime import UTC
from html import escape as html_escape
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.image_uploads import (
    build_safe_segment,
    is_valid_image_payload,
    resolve_image_extension,
)
from app.core.config import settings
from app.core.upload_paths import resolve_upload_storage_root
from app.models import User, UserNote
from app.services.service_errors import PayloadTooLargeError, ValidationError

CONTENT_MAX_BYTES = 20 * 1024
SEARCH_SNIPPET_WINDOW = 40
SEARCH_MAX_HITS = 20
SEARCH_MAX_KEYWORD_LEN = 100
SEARCH_MAX_TOKENS = 8


def _to_ms(dt) -> int | None:
    if dt is None:
        return None
    return int(dt.replace(tzinfo=UTC).timestamp() * 1000)


def _serialize(note: UserNote | None, *, exam_code: str, point_id: str) -> dict:
    if note is None:
        return {
            "examCode": exam_code,
            "pointId": point_id,
            "contentMarkdown": "",
            "updatedAt": None,
        }
    return {
        "examCode": note.exam_code,
        "pointId": note.point_id,
        "contentMarkdown": note.content_markdown or "",
        "updatedAt": _to_ms(note.updated_at),
    }


def _find(db: Session, *, user_id: int, exam_code: str, point_id: str) -> UserNote | None:
    return db.execute(
        select(UserNote).where(
            UserNote.user_id == user_id,
            UserNote.exam_code == exam_code,
            UserNote.point_id == point_id,
        )
    ).scalar_one_or_none()


def get_or_empty(db: Session, *, user: User, exam_code: str, point_id: str) -> dict:
    note = _find(db, user_id=user.id, exam_code=exam_code, point_id=point_id)
    return _serialize(note, exam_code=exam_code, point_id=point_id)


def upsert(
    db: Session,
    *,
    user: User,
    exam_code: str,
    point_id: str,
    content_markdown: str,
) -> dict:
    text = content_markdown or ""
    if len(text.encode("utf-8")) > CONTENT_MAX_BYTES:
        raise ValidationError({
            "message": "笔记内容超出 20KB 上限。",
            "maxBytes": CONTENT_MAX_BYTES,
        })

    note = _find(db, user_id=user.id, exam_code=exam_code, point_id=point_id)
    if note is None:
        note = UserNote(
            user_id=user.id,
            exam_code=exam_code,
            point_id=point_id,
            content_markdown=text,
        )
        db.add(note)
    else:
        note.content_markdown = text

    db.commit()
    db.refresh(note)
    return _serialize(note, exam_code=exam_code, point_id=point_id)


def _resolve_note_upload_root() -> Path:
    return (
        resolve_upload_storage_root(settings.upload_root) / settings.user_note_upload_dir
    ).resolve()


def _tokenize_keyword(keyword: str) -> list[str]:
    raw = (keyword or "").strip()
    if not raw:
        return []
    tokens: list[str] = []
    for piece in re.split(r"\s+", raw):
        if piece and piece not in tokens:
            tokens.append(piece)
        if len(tokens) >= SEARCH_MAX_TOKENS:
            break
    return tokens


def _collapse_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _build_snippet(content: str, tokens: list[str]) -> str:
    flat = _collapse_whitespace(content)
    if not flat:
        return ""

    lower = flat.lower()
    first_pos = -1
    for token in tokens:
        pos = lower.find(token.lower())
        if pos >= 0 and (first_pos < 0 or pos < first_pos):
            first_pos = pos

    if first_pos < 0:
        window_text = flat[: SEARCH_SNIPPET_WINDOW * 2]
        suffix = "…" if len(flat) > len(window_text) else ""
        return html_escape(window_text) + suffix

    start = max(0, first_pos - SEARCH_SNIPPET_WINDOW)
    end = min(len(flat), first_pos + SEARCH_SNIPPET_WINDOW)
    window_text = flat[start:end]
    escaped_window = html_escape(window_text)

    escaped_tokens = [re.escape(html_escape(tok)) for tok in tokens if tok]
    if escaped_tokens:
        pattern = re.compile("(" + "|".join(escaped_tokens) + ")", re.IGNORECASE)
        escaped_window = pattern.sub(
            lambda m: f'<span class="match-highlight">{m.group(0)}</span>',
            escaped_window,
        )

    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(flat) else ""
    return f"{prefix}{escaped_window}{suffix}"


def search_notes(
    db: Session,
    *,
    user: User,
    exam_code: str,
    keyword: str,
    limit: int = SEARCH_MAX_HITS,
) -> dict:
    tokens = _tokenize_keyword(keyword)
    if not tokens:
        raise ValidationError("搜索关键词不能为空")
    if len(keyword or "") > SEARCH_MAX_KEYWORD_LEN:
        raise ValidationError(f"搜索关键词不能超过 {SEARCH_MAX_KEYWORD_LEN} 个字符")

    capped_limit = max(1, min(int(limit or SEARCH_MAX_HITS), SEARCH_MAX_HITS))
    stmt = select(UserNote).where(
        UserNote.user_id == user.id,
        UserNote.exam_code == exam_code,
    )
    for token in tokens:
        stmt = stmt.where(UserNote.content_markdown.ilike(f"%{token}%"))
    stmt = stmt.order_by(UserNote.updated_at.desc()).limit(capped_limit)

    notes = db.execute(stmt).scalars().all()
    hits = [
        {
            "pointId": note.point_id,
            "updatedAt": _to_ms(note.updated_at),
            "snippetHtml": _build_snippet(note.content_markdown or "", tokens),
        }
        for note in notes
    ]
    return {
        "keywords": tokens,
        "hits": hits,
        "total": len(hits),
        "limit": capped_limit,
    }


def save_note_image(*, user: User, file: UploadFile) -> dict:
    content_type = file.content_type or ""
    filename = file.filename or ""
    extension = resolve_image_extension(content_type, filename)
    if not extension:
        raise ValidationError("仅支持 PNG、JPG、WebP、GIF 图片")

    content = file.file.read()
    if not content:
        raise ValidationError("上传文件不能为空")
    if len(content) > settings.user_note_upload_max_bytes:
        raise PayloadTooLargeError(
            f"图片不能超过 {settings.user_note_upload_max_bytes // (1024 * 1024)}MB"
        )
    if not is_valid_image_payload(extension, content):
        raise ValidationError("上传的文件不是有效图片")

    upload_root = _resolve_note_upload_root()
    user_dir = (upload_root / str(user.id)).resolve()
    try:
        user_dir.relative_to(upload_root)
    except ValueError as exc:
        raise ValidationError("笔记图片路径非法") from exc
    user_dir.mkdir(parents=True, exist_ok=True)

    stem = Path(filename).stem
    safe_basename = build_safe_segment(stem, fallback="image", max_length=32)
    resolved_filename = f"{safe_basename}-{secrets.token_hex(6)}{extension}"
    target = (user_dir / resolved_filename).resolve()
    try:
        target.relative_to(upload_root)
    except ValueError as exc:
        raise ValidationError("笔记图片路径非法") from exc

    target.write_bytes(content)
    asset_url = f"/{settings.user_note_upload_dir}/{user.id}/{resolved_filename}"
    alt_text = "图片"
    return {
        "assetUrl": asset_url,
        "altText": alt_text,
        "markdown": f"![{alt_text}]({asset_url})",
    }
