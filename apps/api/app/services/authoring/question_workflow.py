from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Comment, Question, UserAnswerSubmission, UserQuestionTag, WrongBookItem
from app.services.service_errors import NotFoundError

from .draft_transform import validate_and_transform_file, validate_and_transform_payload
from .markdown_codec import (
    DEFAULT_QUESTION_SOURCE_ROOT,
    build_question_markdown,
    get_question_source_path,
    save_question_markdown,
)
from .question_record import build_question_row_from_model, serialize_question_row, upsert_question_row


def build_empty_relation_summary() -> dict:
    return {
        "commentCount": 0,
        "tagCount": 0,
        "wrongBookCount": 0,
        "submissionCount": 0,
    }


def normalize_question_uid(question_uid: str | None = None) -> str:
    return str(question_uid or "").strip()


def build_question_target_path(row: dict, source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT) -> str:
    return str((source_root / str(row["exam_code"]) / str(row["year"]) / f"{row['question_id']}.md").resolve())


def build_question_source_summary(*, has_markdown: bool, has_database: bool, loaded_from: str, sync_status: str) -> dict:
    return {
        "hasMarkdown": has_markdown,
        "hasDatabase": has_database,
        "loadedFrom": loaded_from,
        "syncStatus": sync_status,
    }


def build_relation_counts(db: Session, question_uids: list[str]) -> dict[str, dict]:
    base = {
        question_uid: build_empty_relation_summary()
        for question_uid in [normalize_question_uid(item) for item in question_uids]
        if question_uid
    }
    if not base:
        return {}

    datasets = [
        ("commentCount", Comment),
        ("tagCount", UserQuestionTag),
        ("wrongBookCount", WrongBookItem),
        ("submissionCount", UserAnswerSubmission),
    ]

    for field_name, model in datasets:
        rows = db.execute(
            select(model.question_uid, func.count())
            .where(model.question_uid.in_(list(base.keys())))
            .group_by(model.question_uid)
        ).all()
        for question_uid, count in rows:
            if question_uid in base:
                base[question_uid][field_name] = int(count or 0)

    return base


def rows_match_for_sync(database_row: dict | None, markdown_row: dict | None) -> bool:
    if not database_row or not markdown_row:
        return False
    return {**database_row, "question_uid": None} == {**markdown_row, "question_uid": None}


def serialize_question_workflow_response(row: dict, markdown: str) -> dict:
    return {
        "question": serialize_question_row(row),
        "markdown": markdown,
        "targetPath": build_question_target_path(row),
        "previewMode": "server",
    }


def get_question_source_snapshot(question: Question) -> tuple[dict, str, dict]:
    database_row = build_question_row_from_model(question)
    file_path = get_question_source_path(question.exam_code, question.year, question.question_id)
    markdown_row = None
    markdown_text = None
    markdown_exists = file_path.exists()

    if markdown_exists:
        markdown_text = file_path.read_text(encoding="utf-8")
        try:
            markdown_row = validate_and_transform_file(file_path, question.year, question.exam_code)
        except ValueError:
            markdown_row = None

    if markdown_row and database_row:
        sync_status = "synced" if rows_match_for_sync(database_row, markdown_row) else "mismatch"
    elif markdown_row:
        sync_status = "markdown-only"
    elif markdown_exists:
        sync_status = "markdown-invalid"
    else:
        sync_status = "database-only"

    row = database_row
    if markdown_row:
        row = {**markdown_row, "question_uid": database_row["question_uid"]}

    markdown = markdown_text or build_question_markdown(row)
    source_summary = build_question_source_summary(
        has_markdown=markdown_exists,
        has_database=True,
        loaded_from="markdown" if markdown_row else "database",
        sync_status=sync_status,
    )
    return row, markdown, source_summary


def search_existing_questions_payload(
    db: Session,
    *,
    exam_code: str,
    year: int | None = None,
    question_id: int | None = None,
    section: str | None = None,
    keyword: str | None = None,
    limit: int = 120,
) -> dict:
    stmt = select(Question).where(Question.exam_code == exam_code)
    if year is not None:
        stmt = stmt.where(Question.year == year)
    if question_id is not None:
        stmt = stmt.where(Question.question_id == question_id)
    if section:
        stmt = stmt.where(Question.section == section)
    if keyword:
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.where(Question.title.like(like_keyword) | Question.stem.like(like_keyword))

    questions = db.scalars(
        stmt.order_by(Question.year.desc(), Question.question_id.asc(), Question.id.asc()).limit(limit)
    ).all()
    relation_counts = build_relation_counts(db, [question.question_uid for question in questions])

    items = []
    for question in questions:
        row, _markdown, source_summary = get_question_source_snapshot(question)
        items.append(
            {
                **serialize_question_row(row),
                "targetPath": build_question_target_path(row),
                "sourceSummary": source_summary,
                "relationSummary": relation_counts.get(question.question_uid, build_empty_relation_summary()),
            }
        )

    return {
        "filters": {"examCode": exam_code, "year": year, "questionId": question_id, "section": section, "keyword": keyword},
        "total": len(items),
        "items": items,
    }


def load_existing_question_draft_payload(db: Session, *, question_uid: str) -> dict:
    normalized_uid = normalize_question_uid(question_uid)
    if not normalized_uid:
        raise ValueError("questionUid 不能为空")

    question = db.scalar(select(Question).where(Question.question_uid == normalized_uid))
    if not question:
        raise NotFoundError("题目不存在")

    row, markdown, source_summary = get_question_source_snapshot(question)
    relation_summary = build_relation_counts(db, [normalized_uid]).get(normalized_uid, build_empty_relation_summary())

    return {
        "message": "题目已载入，可继续编辑。",
        "sourceSummary": source_summary,
        "relationSummary": relation_summary,
        **serialize_question_workflow_response(row, markdown),
    }


def preview_question_draft_payload(payload: dict) -> dict:
    row = validate_and_transform_payload(payload)
    markdown = build_question_markdown(row)
    return {
        "message": "预览已生成，可继续检查内容。",
        **serialize_question_workflow_response(row, markdown),
    }


def save_question_draft_payload(db: Session, payload: dict, *, overwrite: bool) -> dict:
    row = validate_and_transform_payload(payload)
    normalized_uid = normalize_question_uid(payload.get("questionUid"))

    if normalized_uid:
        question = db.scalar(select(Question).where(Question.question_uid == normalized_uid))
        if not question:
            raise NotFoundError("题目不存在")
        row["question_uid"] = normalized_uid

    file_path, markdown = save_question_markdown(row, overwrite=overwrite)
    source_summary = build_question_source_summary(
        has_markdown=True,
        has_database=bool(normalized_uid),
        loaded_from="markdown",
        sync_status="mismatch" if normalized_uid else "markdown-only",
    )
    relation_summary = build_relation_counts(db, [normalized_uid]).get(normalized_uid, build_empty_relation_summary())

    return {
        "message": "题目源文件已保存到 content/questions 目录。",
        "savedPath": str(file_path.resolve()),
        "sourceSummary": source_summary,
        "relationSummary": relation_summary,
        **serialize_question_workflow_response(row, markdown),
    }


def publish_question_draft_payload(db: Session, payload: dict, *, overwrite: bool) -> dict:
    row = validate_and_transform_payload(payload)
    normalized_uid = normalize_question_uid(payload.get("questionUid"))
    previous_file_path = None
    if normalized_uid:
        existing_question = db.scalar(select(Question).where(Question.question_uid == normalized_uid))
        if not existing_question:
            raise NotFoundError("题目不存在")
        previous_file_path = get_question_source_path(
            existing_question.exam_code,
            existing_question.year,
            existing_question.question_id,
        )

    file_path, markdown = save_question_markdown(row, overwrite=overwrite)
    action, question = upsert_question_row(db, row)
    db.commit()
    db.refresh(question)

    if previous_file_path and previous_file_path.resolve() != file_path.resolve() and previous_file_path.exists():
        previous_file_path.unlink()

    relation_summary = build_relation_counts(db, [question.question_uid]).get(question.question_uid, build_empty_relation_summary())

    return {
        "message": "题目已保存并发布。",
        "savedPath": str(file_path.resolve()),
        "publishAction": action,
        "sourceSummary": build_question_source_summary(
            has_markdown=True,
            has_database=True,
            loaded_from="markdown",
            sync_status="synced",
        ),
        "relationSummary": relation_summary,
        **serialize_question_workflow_response(build_question_row_from_model(question), markdown),
    }
