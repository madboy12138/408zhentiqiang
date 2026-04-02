from dataclasses import dataclass
from pathlib import Path
import secrets
from urllib.parse import urlparse

from app.core.config import settings


backend_root = Path(__file__).resolve().parents[2]
upload_root = (backend_root / settings.upload_root).resolve()
avatar_upload_root = (upload_root / settings.avatar_upload_dir).resolve()
avatar_upload_route_prefix = f"/{settings.upload_root}/{settings.avatar_upload_dir}/"
ALLOWED_AVATAR_CONTENT_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
ALLOWED_AVATAR_EXTENSIONS = {extension: content_type for content_type, extension in ALLOWED_AVATAR_CONTENT_TYPES.items()}


@dataclass(frozen=True)
class SavedAvatarFile:
    url: str
    path: Path


def resolve_avatar_extension(content_type: str | None, filename: str | None) -> str:
    normalized_content_type = str(content_type or "").lower()
    extension = ALLOWED_AVATAR_CONTENT_TYPES.get(normalized_content_type)
    if extension:
        return extension

    raw_suffix = Path(str(filename or "")).suffix.lower()
    if raw_suffix == ".jpeg":
        raw_suffix = ".jpg"
    if raw_suffix in ALLOWED_AVATAR_EXTENSIONS:
        return raw_suffix
    return ""


def is_valid_image_payload(extension: str, content: bytes) -> bool:
    if extension == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if extension in {".jpg", ".jpeg"}:
        return content.startswith(b"\xff\xd8\xff")
    if extension == ".gif":
        return content.startswith((b"GIF87a", b"GIF89a"))
    if extension == ".webp":
        return content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    return False


def ensure_avatar_upload_dir() -> None:
    avatar_upload_root.mkdir(parents=True, exist_ok=True)


def build_uploaded_avatar_url(base_url: str, filename: str) -> str:
    return f"{str(base_url or '').rstrip('/')}{avatar_upload_route_prefix}{filename}"


def store_avatar_bytes(
    *,
    user_id: int,
    request_base_url: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> SavedAvatarFile:
    extension = resolve_avatar_extension(content_type, filename)
    if not extension:
        raise ValueError("仅支持 PNG、JPG、WebP、GIF 图片")
    if not content:
        raise ValueError("上传文件不能为空")
    if len(content) > settings.avatar_upload_max_bytes:
        raise ValueError("头像图片不能超过 2MB")
    if not is_valid_image_payload(extension, content):
        raise ValueError("上传的文件不是有效图片")

    ensure_avatar_upload_dir()
    target_filename = f"user-{user_id}-{secrets.token_hex(8)}{extension}"
    target = avatar_upload_root / target_filename
    target.write_bytes(content)
    return SavedAvatarFile(
        url=build_uploaded_avatar_url(request_base_url, target_filename),
        path=target,
    )


def remove_saved_avatar_path(path: Path | str | None) -> None:
    if not path:
        return
    candidate = Path(path)
    if candidate.is_file():
        candidate.unlink(missing_ok=True)


def remove_managed_avatar_file(avatar: str | None) -> None:
    normalized = str(avatar or "").strip()
    if not normalized:
        return

    parsed = urlparse(normalized)
    if not parsed.path.startswith(avatar_upload_route_prefix):
        return

    candidate = (backend_root / parsed.path.lstrip("/")).resolve()
    try:
        candidate.relative_to(avatar_upload_root)
    except ValueError:
        return

    if candidate.is_file():
        candidate.unlink(missing_ok=True)
