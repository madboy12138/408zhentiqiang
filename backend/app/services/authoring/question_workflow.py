from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question
from app.services.question_authoring import (
    DEFAULT_QUESTION_SOURCE_ROOT,
    build_question_markdown,
    build_question_row_from_model,
    get_question_source_path,
    serialize_question_row,
    save_question_markdown,
    upsert_question_row,
    validate_and_transform_file,
    validate_and_transform_payload,
)
from app.services.service_errors import NotFoundError


def build_question_target_path(row: dict, source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT) -> str:
    return str((source_root / str(row["year"]) / f"{row['question_id']}.md").resolve())


def build_question_source_summary(*, has_markdown: bool, has_database: bool, loaded_from: str, sync_status: str) -> dict:
    return {
        "hasMarkdown": has_markdown,
        "hasDatabase": has_database,
        "loadedFrom": loaded_from,
        "syncStatus": sync_status,
    }


def serialize_question_workflow_response(row: dict, markdown: str) -> dict:
    return {
        "question": serialize_question_row(row),
        "markdown": markdown,
        "targetPath": build_question_target_path(row),
        "previewMode": "server",
    }


def load_existing_question_draft_payload(db: Session, *, year: int, question_id: int) -> dict:
    file_path = get_question_source_path(year, question_id)
    markdown_row = None
    markdown_text = None

    if file_path.exists():
        markdown_row = validate_and_transform_file(file_path, year)
        markdown_text = file_path.read_text(encoding="utf-8")

    stmt = select(Question).where(Question.year == year, Question.question_id == question_id)
    database_question = db.scalar(stmt)
    database_row = build_question_row_from_model(database_question) if database_question else None

    if not markdown_row and not database_row:
        raise NotFoundError("未找到对应题目，请先录入后再读取。")

    if markdown_row and database_row:
        sync_status = "synced" if markdown_row == database_row else "mismatch"
    elif markdown_row:
        sync_status = "markdown-only"
    else:
        sync_status = "database-only"

    row = markdown_row or database_row
    if row is markdown_row and database_row and database_row.get("question_uid"):
        row = {**row, "question_uid": database_row["question_uid"]}
    markdown = markdown_text or build_question_markdown(row)
    loaded_from = "markdown" if markdown_row else "database"

    return {
        "message": "题目已载入，可继续编辑。",
        "sourceSummary": build_question_source_summary(
            has_markdown=bool(markdown_row),
            has_database=bool(database_row),
            loaded_from=loaded_from,
            sync_status=sync_status,
        ),
        **serialize_question_workflow_response(row, markdown),
    }


def preview_question_draft_payload(payload: dict) -> dict:
    row = validate_and_transform_payload(payload)
    markdown = build_question_markdown(row)
    return {
        "message": "预览已生成，可继续检查内容。",
        **serialize_question_workflow_response(row, markdown),
    }


def save_question_draft_payload(payload: dict, *, overwrite: bool) -> dict:
    row = validate_and_transform_payload(payload)
    file_path, markdown = save_question_markdown(row, overwrite=overwrite)
    return {
        "message": "题目源文件已保存到 content/questions 目录。",
        "savedPath": str(file_path.resolve()),
        **serialize_question_workflow_response(row, markdown),
    }


def publish_question_draft_payload(db: Session, payload: dict, *, overwrite: bool) -> dict:
    row = validate_and_transform_payload(payload)
    file_path, markdown = save_question_markdown(row, overwrite=overwrite)
    action, question = upsert_question_row(db, row)
    db.commit()

    return {
        "message": "题目已保存并发布。",
        "savedPath": str(file_path.resolve()),
        "publishAction": action,
        **serialize_question_workflow_response(build_question_row_from_model(question), markdown),
    }
