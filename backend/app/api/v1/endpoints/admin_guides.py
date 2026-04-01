import re
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.error_mapping import to_http_exception
from app.api.deps import get_current_admin_user
from app.core.config import settings
from app.db.session import get_db
from app.services.authoring.guide_workflow import (
    load_existing_guide_draft_payload,
    preview_guide_draft_payload,
    publish_guide_draft_payload,
    save_guide_draft_payload,
)
from app.services.service_errors import NotFoundError

router = APIRouter(dependencies=[Depends(get_current_admin_user)])
backend_root = Path(__file__).resolve().parents[4]
guide_asset_root = (backend_root.parent / "my-vue-app" / "public" / "guide-assets").resolve()
ALLOWED_GUIDE_IMAGE_CONTENT_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
ALLOWED_GUIDE_IMAGE_EXTENSIONS = {extension: content_type for content_type, extension in ALLOWED_GUIDE_IMAGE_CONTENT_TYPES.items()}


class GuideDraftInput(BaseModel):
    kind: str
    subject: str
    chapterNumber: str = Field(default="")
    pointId: str = Field(default="")
    title: str
    summary: str = Field(default="")
    contentMarkdown: str = Field(default="")
    overwrite: bool = True


def resolve_image_extension(file: UploadFile) -> str:
    content_type = str(file.content_type or "").lower()
    extension = ALLOWED_GUIDE_IMAGE_CONTENT_TYPES.get(content_type)
    if extension:
        return extension

    raw_suffix = Path(str(file.filename or "")).suffix.lower()
    if raw_suffix == ".jpeg":
        raw_suffix = ".jpg"
    if raw_suffix in ALLOWED_GUIDE_IMAGE_EXTENSIONS:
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


def build_safe_segment(value: str, *, fallback: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "-", str(value or "")).strip("-._")
    return (normalized or fallback)[:64]


def build_guide_asset_dir(subject: str, kind: str, target: str) -> Path:
    safe_subject = build_safe_segment(subject, fallback="misc")
    safe_kind = build_safe_segment(kind, fallback="guide")
    safe_target = build_safe_segment(target, fallback="target")
    asset_dir = (guide_asset_root / safe_subject / safe_kind / safe_target).resolve()
    try:
        asset_dir.relative_to(guide_asset_root)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="讲解配图目录非法") from exc
    return asset_dir


def get_next_asset_alt_text(asset_dir: Path) -> str:
    existing_count = 0
    if asset_dir.exists():
        for item in asset_dir.iterdir():
            if item.is_file() and item.suffix.lower() in ALLOWED_GUIDE_IMAGE_EXTENSIONS:
                existing_count += 1
    return f"配图{existing_count + 1}"


@router.get("/load")
def load_existing_guide_draft(
    kind: str,
    subject: str,
    chapter_number: str = "",
    point_id: str = "",
    db: Session = Depends(get_db),
) -> dict:
    try:
        return load_existing_guide_draft_payload(
            db,
            kind=kind,
            subject=subject,
            chapter_number=chapter_number,
            point_id=point_id,
        )
    except NotFoundError as exc:
        raise to_http_exception(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/preview")
def preview_guide_draft(payload: GuideDraftInput) -> dict:
    try:
        return preview_guide_draft_payload(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/save-markdown")
def save_guide_draft(payload: GuideDraftInput) -> dict:
    try:
        return save_guide_draft_payload(payload.model_dump(), overwrite=payload.overwrite)
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/publish")
def publish_guide_draft(payload: GuideDraftInput, db: Session = Depends(get_db)) -> dict:
    try:
        return publish_guide_draft_payload(db, payload.model_dump(), overwrite=payload.overwrite)
    except FileExistsError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        raise


@router.post("/upload-image")
async def upload_guide_image(
    subject: str = Form(...),
    kind: str = Form(...),
    target: str = Form(...),
    file: UploadFile = File(...),
) -> dict:
    extension = resolve_image_extension(file)
    if not extension:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 PNG、JPG、WebP、GIF 图片")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上传文件不能为空")
    if len(content) > settings.question_asset_upload_max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"讲解配图不能超过 {settings.question_asset_upload_max_bytes // (1024 * 1024)}MB",
        )
    if not is_valid_image_payload(extension, content):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上传的文件不是有效图片")

    asset_dir = build_guide_asset_dir(subject, kind, target)
    asset_dir.mkdir(parents=True, exist_ok=True)

    alt_text = get_next_asset_alt_text(asset_dir)
    safe_basename = build_safe_segment(Path(str(file.filename or "")).stem, fallback="image")
    filename = f"{safe_basename}-{secrets.token_hex(4)}{extension}"
    target_path = (asset_dir / filename).resolve()
    try:
        target_path.relative_to(guide_asset_root)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="讲解配图路径非法") from exc

    target_path.write_bytes(content)
    asset_url = f"/guide-assets/{build_safe_segment(subject, fallback='misc')}/{build_safe_segment(kind, fallback='guide')}/{build_safe_segment(target, fallback='target')}/{filename}"
    markdown = f"![{alt_text}]({asset_url})"

    return {
        "message": "图片已上传，可直接插入到讲解正文中。",
        "subject": subject,
        "kind": kind,
        "target": target,
        "assetUrl": asset_url,
        "altText": alt_text,
        "markdown": markdown,
        "savedPath": str(target_path),
    }
