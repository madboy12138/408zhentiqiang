from sqlalchemy.orm import Session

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
from app.services.service_errors import NotFoundError


def build_guide_source_summary(*, has_markdown: bool, has_database: bool, loaded_from: str, sync_status: str) -> dict:
    return {
        "hasMarkdown": has_markdown,
        "hasDatabase": has_database,
        "loadedFrom": loaded_from,
        "syncStatus": sync_status,
    }


def build_guide_target_path(row: dict) -> str:
    return str(
        get_guide_source_path(
            row["exam_code"],
            row["kind"],
            row["section"],
            chapter_number=row["chapter_number"],
            point_id=row["point_id"],
        ).resolve()
    )


def serialize_guide_workflow_response(row: dict, markdown: str) -> dict:
    return {
        "guide": serialize_guide_row(row),
        "markdown": markdown,
        "targetPath": build_guide_target_path(row),
        "previewMode": "server",
    }


def load_existing_guide_draft_payload(
    db: Session,
    *,
    exam_code: str,
    kind: str,
    section: str,
    chapter_number: str = "",
    point_id: str = "",
) -> dict:
    normalized_target = validate_and_transform_payload(
        {
            "examCode": exam_code,
            "kind": kind,
            "section": section,
            "chapterNumber": chapter_number,
            "pointId": point_id,
            "title": "__placeholder__",
            "summary": "",
            "contentMarkdown": "__placeholder__",
        }
    )

    file_path = get_guide_source_path(
        normalized_target["exam_code"],
        normalized_target["kind"],
        normalized_target["section"],
        chapter_number=normalized_target["chapter_number"],
        point_id=normalized_target["point_id"],
    )
    markdown_row = None
    markdown_text = None
    if file_path.exists():
        markdown_row = validate_and_transform_file(file_path)
        markdown_text = file_path.read_text(encoding="utf-8")

    database_guide = find_guide_by_target(
        db,
        exam_code=normalized_target["exam_code"],
        kind=normalized_target["kind"],
        section=normalized_target["section"],
        chapter_number=normalized_target["chapter_number"],
        point_id=normalized_target["point_id"],
    )
    database_row = build_guide_row_from_model(database_guide) if database_guide else None

    if not markdown_row and not database_row:
        raise NotFoundError("未找到对应讲解，请先录入后再读取。")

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
        "sourceSummary": build_guide_source_summary(
            has_markdown=bool(markdown_row),
            has_database=bool(database_row),
            loaded_from=loaded_from,
            sync_status=sync_status,
        ),
        **serialize_guide_workflow_response(row, markdown),
    }


def preview_guide_draft_payload(payload: dict) -> dict:
    row = validate_and_transform_payload(payload)
    markdown = build_guide_markdown(row)
    return {
        "message": "预览已生成，可继续检查内容。",
        **serialize_guide_workflow_response(row, markdown),
    }


def save_guide_draft_payload(payload: dict, *, overwrite: bool) -> dict:
    row = validate_and_transform_payload(payload)
    file_path, markdown = save_guide_markdown(row, overwrite=overwrite)
    return {
        "message": "讲解源文件已保存到 guides 目录。",
        "savedPath": str(file_path.resolve()),
        **serialize_guide_workflow_response(row, markdown),
    }


def publish_guide_draft_payload(db: Session, payload: dict, *, overwrite: bool) -> dict:
    row = validate_and_transform_payload(payload)
    file_path, markdown = save_guide_markdown(row, overwrite=overwrite)
    action, guide = upsert_guide_row(db, row)
    db.commit()

    return {
        "message": "讲解已保存并发布。",
        "savedPath": str(file_path.resolve()),
        "publishAction": action,
        **serialize_guide_workflow_response(build_guide_row_from_model(guide), markdown),
    }
