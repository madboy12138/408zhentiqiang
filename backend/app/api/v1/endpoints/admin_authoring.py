from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.models import Question
from app.services.question_authoring import (
    DEFAULT_QUESTION_SOURCE_ROOT,
    build_question_row_from_model,
    build_question_markdown,
    get_question_source_path,
    serialize_question_row,
    save_question_markdown,
    upsert_question_row,
    validate_and_transform_file,
    validate_and_transform_payload,
)

router = APIRouter(dependencies=[Depends(get_current_admin_user)])


class QuestionOptionInput(BaseModel):
    key: str = Field(default="")
    text: str = Field(default="")


class QuestionSubQuestionInput(BaseModel):
    id: int | None = None
    stem: str = Field(default="")
    answer: str = Field(default="")


class QuestionDraftInput(BaseModel):
    year: int
    questionId: int
    type: str
    subject: str
    title: str
    pointIds: list[str] = Field(default_factory=list)
    options: list[QuestionOptionInput] = Field(default_factory=list)
    answer: str = Field(default="")
    stem: str = Field(default="")
    analysis: str = Field(default="")
    subQuestions: list[QuestionSubQuestionInput] = Field(default_factory=list)
    overwrite: bool = True


def build_target_path(row: dict, source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT) -> str:
    return str((source_root / str(row["year"]) / f"{row['question_id']}.md").resolve())


def serialize_response(row: dict, markdown: str) -> dict:
    return {
        "question": serialize_question_row(row),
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
def load_existing_question_draft(year: int, question_id: int, db: Session = Depends(get_db)) -> dict:
    file_path = get_question_source_path(year, question_id)
    markdown_row = None
    markdown_text = None

    if file_path.exists():
        try:
            markdown_row = validate_and_transform_file(file_path, year)
            markdown_text = file_path.read_text(encoding="utf-8")
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    stmt = select(Question).where(Question.year == year, Question.question_id == question_id)
    database_question = db.scalar(stmt)
    database_row = build_question_row_from_model(database_question) if database_question else None

    if not markdown_row and not database_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到对应题目，请先录入后再读取。")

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
        "message": "已读取现有题目，可继续编辑或重新发布。",
        "sourceSummary": build_source_summary(
            has_markdown=bool(markdown_row),
            has_database=bool(database_row),
            loaded_from=loaded_from,
            sync_status=sync_status,
        ),
        **serialize_response(row, markdown),
    }


@router.post("/preview")
def preview_question_draft(payload: QuestionDraftInput) -> dict:
    try:
        row = validate_and_transform_payload(payload.model_dump())
        markdown = build_question_markdown(row)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return {
        "message": "校验通过，已生成 Markdown 预览。",
        **serialize_response(row, markdown),
    }


@router.post("/save-markdown")
def save_question_draft(payload: QuestionDraftInput) -> dict:
    try:
        row = validate_and_transform_payload(payload.model_dump())
        file_path, markdown = save_question_markdown(row, overwrite=payload.overwrite)
    except FileExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return {
        "message": "Markdown 已写入题库目录。",
        "savedPath": str(file_path.resolve()),
        **serialize_response(row, markdown),
    }


@router.post("/publish")
def publish_question_draft(payload: QuestionDraftInput, db: Session = Depends(get_db)) -> dict:
    try:
        row = validate_and_transform_payload(payload.model_dump())
        file_path, markdown = save_question_markdown(row, overwrite=payload.overwrite)
        action, question = upsert_question_row(db, row)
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
        "message": "题目已写入 Markdown 并同步发布到数据库。",
        "savedPath": str(file_path.resolve()),
        "publishAction": action,
        **serialize_response(build_question_row_from_model(question), markdown),
    }
