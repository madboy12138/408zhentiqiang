from pathlib import Path
import re


ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
ALLOWED_IMAGE_EXTENSIONS = {
    extension: content_type for content_type, extension in ALLOWED_IMAGE_CONTENT_TYPES.items()
}


def resolve_image_extension(content_type: str | None, filename: str | None) -> str:
    normalized_content_type = str(content_type or "").lower()
    extension = ALLOWED_IMAGE_CONTENT_TYPES.get(normalized_content_type)
    if extension:
        return extension

    raw_suffix = Path(str(filename or "")).suffix.lower()
    if raw_suffix == ".jpeg":
        raw_suffix = ".jpg"
    if raw_suffix in ALLOWED_IMAGE_EXTENSIONS:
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


def build_safe_segment(value: str, *, fallback: str, max_length: int = 64) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "-", str(value or "")).strip("-._")
    return (normalized or fallback)[:max_length]
