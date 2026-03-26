import re
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.core.config import settings
from app.db.session import get_db
from app.services.knowledge_authoring import (
    build_guide_markdown,
    build_guide_row_from_model,
    find_guide_by_target,
    get_guide_source_path,
    save_guide_markdown,
    serialize_guide_row,
    upsert_guide_row,
    validate_and_transform_file,
    validate_and_transform_payload,
)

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


def build_target_path(row: dict) -> str:
    return str(
        get_guide_source_path(
            row["kind"],
            row["subject"],
            chapter_number=row["chapter_number"],
            point_id=row["point_id"],
        ).resolve()
    )


def serialize_response(row: dict, markdown: str) -> dict:
    return {
        "guide": serialize_guide_row(row),
        "markdown": markdown,
        "targetPath": build_target_path(row),
        "previewMode": "server",
    }


def build_source_summary(*, has_markdown: bool, has_database: bool, loaded_from: str, sync_status: str) -> dict:
    return {
        "hasMarkdown": has_markdown,
        "hasDatabase": has_database,
        "loadedFrom": loaded_from,
        "syncStatus": sync_status,
    }


@router.get("/load")
def load_existing_guide_draft(
    kind: str,
    subject: str,
    chapter_number: str = "",
    point_id: str = "",
    db: Session = Depends(get_db),
) -> dict:
    try:
        normalized_target = validate_and_transform_payload(
            {
                "kind": kind,
                "subject": subject,
                "chapterNumber": chapter_number,
                "pointId": point_id,
                "title": "__placeholder__",
                "summary": "",
                "contentMarkdown": "__placeholder__",
            }
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    file_path = get_guide_source_path(
        normalized_target["kind"],
        normalized_target["subject"],
        chapter_number=normalized_target["chapter_number"],
        point_id=normalized_target["point_id"],
    )
    markdown_row = None
    markdown_text = None
    if file_path.exists():
        try:
            markdown_row = validate_and_transform_file(file_path)
            markdown_text = file_path.read_text(encoding="utf-8")
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    database_guide = find_guide_by_target(
        db,
        kind=normalized_target["kind"],
        subject=normalized_target["subject"],
        chapter_number=normalized_target["chapter_number"],
        point_id=normalized_target["point_id"],
    )
    database_row = build_guide_row_from_model(database_guide) if database_guide else None

    if not markdown_row and not database_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到对应讲解，请先录入后再读取。")

    if markdown_row and database_row:
        comparable_db_row = {key: value for key, value in database_row.items() if key != "guide_uid"}
        sync_status = "synced" if markdown_row == comparable_db_row else "mismatch"
    elif markdown_row:
        sync_status = "markdown-only"
    else:
        sync_status = "database-only"

    row = markdown_row or database_row
    if row is markdown_row and database_row and database_row.get("guide_uid"):
        row = {**row, "guide_uid": database_row["guide_uid"]}
    markdown = markdown_text or build_guide_markdown(row)
    loaded_from = "markdown" if markdown_row else "database"

    return {
        "message": "讲解已载入，可继续编辑。",
        "sourceSummary": build_source_summary(
            has_markdown=bool(markdown_row),
            has_database=bool(database_row),
            loaded_from=loaded_from,
            sync_status=sync_status,
        ),
        **serialize_response(row, markdown),
    }


@router.post("/preview")
def preview_guide_draft(payload: GuideDraftInput) -> dict:
    try:
        row = validate_and_transform_payload(payload.model_dump())
        markdown = build_guide_markdown(row)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return {
        "message": "预览已生成，可继续检查内容。",
        **serialize_response(row, markdown),
    }


@router.post("/save-markdown")
def save_guide_draft(payload: GuideDraftInput) -> dict:
    try:
        row = validate_and_transform_payload(payload.model_dump())
        file_path, markdown = save_guide_markdown(row, overwrite=payload.overwrite)
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return {
        "message": "讲解源文件已保存到 guides 目录。",
        "savedPath": str(file_path.resolve()),
        **serialize_response(row, markdown),
    }


@router.post("/publish")
def publish_guide_draft(payload: GuideDraftInput, db: Session = Depends(get_db)) -> dict:
    try:
        row = validate_and_transform_payload(payload.model_dump())
        file_path, markdown = save_guide_markdown(row, overwrite=payload.overwrite)
        action, guide = upsert_guide_row(db, row)
        db.commit()
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        raise

    return {
        "message": "讲解已保存并发布。",
        "savedPath": str(file_path.resolve()),
        "publishAction": action,
        **serialize_response(build_guide_row_from_model(guide), markdown),
    }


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
