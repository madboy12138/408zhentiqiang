from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import HTTPException, status

from app.adapters.image_uploads import (
    ALLOWED_IMAGE_EXTENSIONS,
    build_safe_segment,
    is_valid_image_payload,
    resolve_image_extension,
)
from app.core.config import settings


question_asset_root = Path(settings.question_asset_root).resolve()
ALLOWED_QUESTION_IMAGE_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS


def build_safe_asset_basename(filename: str) -> str:
    stem = Path(str(filename or "")).stem
    return build_safe_segment(stem, fallback="image", max_length=48)


def build_question_asset_dir(exam_code: str, year: int, question_id: int) -> Path:
    target = (question_asset_root / str(exam_code) / str(year) / str(question_id)).resolve()
    try:
        target.relative_to(question_asset_root)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="题图目录非法") from exc
    return target


def get_next_asset_alt_text(asset_dir: Path) -> str:
    existing_count = 0
    if asset_dir.exists():
        for item in asset_dir.iterdir():
            if item.is_file() and item.suffix.lower() in ALLOWED_QUESTION_IMAGE_EXTENSIONS:
                existing_count += 1
    return f"图{existing_count + 1}"


def save_question_image_asset(
    *,
    exam_code: str,
    year: int,
    question_id: int,
    filename: str,
    content_type: str,
    content: bytes,
) -> dict:
    if not str(exam_code or "").strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="examCode 不能为空")
    if year <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="year 必须是正整数")
    if question_id <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="questionId 必须是正整数")

    extension = resolve_image_extension(content_type, filename)
    if not extension:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仅支持 PNG、JPG、WebP、GIF 图片")

    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上传文件不能为空")
    if len(content) > settings.question_asset_upload_max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"题图不能超过 {settings.question_asset_upload_max_bytes // (1024 * 1024)}MB",
        )
    if not is_valid_image_payload(extension, content):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上传的文件不是有效图片")

    asset_dir = build_question_asset_dir(exam_code, year, question_id)
    asset_dir.mkdir(parents=True, exist_ok=True)

    alt_text = get_next_asset_alt_text(asset_dir)
    safe_basename = build_safe_asset_basename(filename)
    resolved_filename = f"{safe_basename}-{secrets.token_hex(4)}{extension}"
    target = (asset_dir / resolved_filename).resolve()
    try:
        target.relative_to(question_asset_root)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="题图路径非法") from exc

    target.write_bytes(content)
    asset_url = f"/question-assets/{exam_code}/{year}/{question_id}/{resolved_filename}"
    markdown = f"![{alt_text}]({asset_url})"

    return {
        "message": "图片已上传，可直接插入到题干或解析。",
        "examCode": exam_code,
        "year": year,
        "questionId": question_id,
        "assetUrl": asset_url,
        "altText": alt_text,
        "markdown": markdown,
        "savedPath": str(target),
    }
