from __future__ import annotations

import secrets
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from app.adapters.image_uploads import (
    ALLOWED_IMAGE_EXTENSIONS,
    build_safe_segment,
    is_valid_image_payload,
    resolve_image_extension,
)
from app.core.config import settings
from app.core.upload_paths import resolve_upload_route_prefix, resolve_upload_storage_root


@dataclass(frozen=True)
class SavedExamSubjectiveAttachment:
    url: str
    path: Path
    filename: str
    content_type: str
    size: int


def get_exam_subjective_upload_root() -> Path:
    return (resolve_upload_storage_root(settings.upload_root) / settings.exam_subjective_upload_dir).resolve()


def get_exam_subjective_upload_route_prefix() -> str:
    return f"{resolve_upload_route_prefix(settings.upload_root)}/{settings.exam_subjective_upload_dir}/"


def ensure_exam_subjective_upload_dir() -> None:
    get_exam_subjective_upload_root().mkdir(parents=True, exist_ok=True)


def build_uploaded_attachment_url(base_url: str, filename: str) -> str:
    return f"{str(base_url or '').rstrip('/')}{get_exam_subjective_upload_route_prefix()}{filename}"


def build_safe_attachment_basename(question_uid: str, filename: str | None) -> str:
    stem = Path(str(filename or "")).stem or question_uid
    return build_safe_segment(stem, fallback="subjective-answer")


def store_exam_subjective_attachment_bytes(
    *,
    user_id: int,
    session_id: int,
    question_uid: str,
    request_base_url: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> SavedExamSubjectiveAttachment:
    extension = resolve_image_extension(content_type, filename)
    if not extension:
        raise ValueError("仅支持 PNG、JPG、WebP、GIF 图片")
    if not content:
        raise ValueError("上传文件不能为空")
    if len(content) > settings.exam_subjective_upload_max_bytes:
        raise ValueError(f"主观题作答图不能超过 {settings.exam_subjective_upload_max_bytes // (1024 * 1024)}MB")
    if not is_valid_image_payload(extension, content):
        raise ValueError("上传的文件不是有效图片")

    ensure_exam_subjective_upload_dir()
    safe_basename = build_safe_attachment_basename(question_uid, filename)
    stored_filename = f"user-{user_id}-session-{session_id}-{safe_basename}-{secrets.token_hex(6)}{extension}"
    target = (get_exam_subjective_upload_root() / stored_filename).resolve()
    try:
        target.relative_to(get_exam_subjective_upload_root())
    except ValueError as exc:
        raise ValueError("作答图路径非法") from exc

    target.write_bytes(content)
    return SavedExamSubjectiveAttachment(
        url=build_uploaded_attachment_url(request_base_url, stored_filename),
        path=target,
        filename=stored_filename,
        content_type=ALLOWED_IMAGE_EXTENSIONS.get(extension, str(content_type or "").lower()),
        size=len(content),
    )


def remove_managed_exam_subjective_attachment(attachment: dict | str | None) -> None:
    if not attachment:
        return

    if isinstance(attachment, dict):
        target_url = str(attachment.get("url") or "").strip()
    else:
        target_url = str(attachment or "").strip()

    if not target_url:
        return

    parsed = urlparse(target_url)
    route_prefix = get_exam_subjective_upload_route_prefix()
    if not parsed.path.startswith(route_prefix):
        return

    upload_root = get_exam_subjective_upload_root()
    relative_upload_path = parsed.path.removeprefix(resolve_upload_route_prefix(settings.upload_root)).lstrip("/")
    candidate = (resolve_upload_storage_root(settings.upload_root) / relative_upload_path).resolve()
    try:
        candidate.relative_to(upload_root)
    except ValueError:
        return

    if candidate.is_file():
        candidate.unlink(missing_ok=True)


def resolve_managed_exam_subjective_attachment_path(attachment: dict | str | None) -> Path | None:
    if not attachment:
        return None

    if isinstance(attachment, dict):
        target_url = str(attachment.get("url") or "").strip()
    else:
        target_url = str(attachment or "").strip()

    if not target_url:
        return None

    parsed = urlparse(target_url)
    route_prefix = get_exam_subjective_upload_route_prefix()
    if not parsed.path.startswith(route_prefix):
        return None

    upload_root = get_exam_subjective_upload_root()
    relative_upload_path = parsed.path.removeprefix(resolve_upload_route_prefix(settings.upload_root)).lstrip("/")
    candidate = (resolve_upload_storage_root(settings.upload_root) / relative_upload_path).resolve()
    try:
        candidate.relative_to(upload_root)
    except ValueError:
        return None

    return candidate if candidate.is_file() else None
