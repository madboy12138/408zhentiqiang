from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Comment, Question, UserAnswerSubmission, UserQuestionTag, WrongBookItem
from app.services.question_authoring import (
    DEFAULT_QUESTION_SOURCE_ROOT,
    build_question_markdown,
    build_question_row_from_model,
    get_question_source_path,
    serialize_question_row,
    update_question_row,
    validate_and_transform_file,
    validate_and_transform_payload,
)
from app.services.service_errors import NotFoundError


def build_admin_question_target_path(row: dict, source_root: Path = DEFAULT_QUESTION_SOURCE_ROOT) -> str:
    return str((source_root / str(row["year"]) / f"{row['question_id']}.md").resolve())


def build_admin_question_source_summary(*, has_markdown: bool, has_database: bool, sync_status: str) -> dict:
    return {
        "hasMarkdown": has_markdown,
        "hasDatabase": has_database,
        "syncStatus": sync_status,
    }


def build_relation_counts(db: Session, question_uids: list[str]) -> dict[str, dict]:
    base = {
        question_uid: {
            "commentCount": 0,
            "tagCount": 0,
            "wrongBookCount": 0,
            "submissionCount": 0,
        }
        for question_uid in question_uids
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


def serialize_admin_question_summary(question: Question, relation_summary: dict, has_markdown: bool) -> dict:
    row = build_question_row_from_model(question)
    payload = serialize_question_row(row)
    payload.update(
        {
            "targetPath": build_admin_question_target_path(row),
            "sourceSummary": build_admin_question_source_summary(
                has_markdown=has_markdown,
                has_database=True,
                sync_status="synced" if has_markdown else "database-only",
            ),
            "relationSummary": relation_summary,
        }
    )
    return payload


def list_admin_questions_payload(
    db: Session,
    *,
    year: int | None = None,
    subject: str | None = None,
    keyword: str | None = None,
    limit: int = 120,
) -> dict:
    stmt = select(Question)
    if year is not None:
        stmt = stmt.where(Question.year == year)
    if subject:
        stmt = stmt.where(Question.subject == subject)
    if keyword:
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.where(Question.title.like(like_keyword) | Question.stem.like(like_keyword))

    questions = db.scalars(
        stmt.order_by(Question.year.desc(), Question.question_id.asc(), Question.id.asc()).limit(limit)
    ).all()
    question_uids = [str(item.question_uid or "").strip() for item in questions]
    relation_counts = build_relation_counts(db, question_uids)

    items = []
    for question in questions:
        file_path = get_question_source_path(question.year, question.question_id)
        items.append(
            serialize_admin_question_summary(
                question,
                relation_counts.get(
                    str(question.question_uid or "").strip(),
                    {
                        "commentCount": 0,
                        "tagCount": 0,
                        "wrongBookCount": 0,
                        "submissionCount": 0,
                    },
                ),
                file_path.exists(),
            )
        )

    return {
        "filters": {"year": year, "subject": subject, "keyword": keyword},
        "total": len(items),
        "items": items,
    }


def get_admin_question_detail_payload(db: Session, *, question_uid: str) -> dict:
    question = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if not question:
        raise NotFoundError("题目不存在")

    file_path = get_question_source_path(question.year, question.question_id)
    markdown_row = None
    markdown_text = None
    if file_path.exists():
        markdown_row = validate_and_transform_file(file_path, question.year)
        markdown_text = file_path.read_text(encoding="utf-8")

    database_row = build_question_row_from_model(question)

    if markdown_row and database_row:
        sync_status = "synced" if {**database_row, "question_uid": None} == {**markdown_row, "question_uid": None} else "mismatch"
    elif markdown_row:
        sync_status = "markdown-only"
    else:
        sync_status = "database-only"

    row = database_row
    if markdown_row:
        row = {**markdown_row, "question_uid": database_row["question_uid"]}

    relation_summary = build_relation_counts(db, [question.question_uid]).get(
        question.question_uid,
        {
            "commentCount": 0,
            "tagCount": 0,
            "wrongBookCount": 0,
            "submissionCount": 0,
        },
    )

    return {
        "message": "题目详情已载入，可继续编辑。",
        "question": serialize_question_row(row),
        "markdown": markdown_text or build_question_markdown(row),
        "targetPath": build_admin_question_target_path(row),
        "sourceSummary": build_admin_question_source_summary(
            has_markdown=bool(markdown_row),
            has_database=True,
            sync_status=sync_status,
        ),
        "relationSummary": relation_summary,
    }


def update_admin_question_payload(db: Session, *, question_uid: str, payload: dict) -> dict:
    row = validate_and_transform_payload(payload)
    question, update_summary = update_question_row(
        db,
        question_uid=question_uid,
        row=row,
    )
    db.commit()
    db.refresh(question)

    relation_summary = build_relation_counts(db, [question.question_uid]).get(
        question.question_uid,
        {
            "commentCount": 0,
            "tagCount": 0,
            "wrongBookCount": 0,
            "submissionCount": 0,
        },
    )

    return {
        "message": "题目已更新，相关学习记录已同步。",
        "question": serialize_question_row(build_question_row_from_model(question)),
        "markdown": update_summary["markdown"],
        "targetPath": build_admin_question_target_path(build_question_row_from_model(question)),
        "sourceSummary": build_admin_question_source_summary(
            has_markdown=True,
            has_database=True,
            sync_status="synced",
        ),
        "relationSummary": relation_summary,
        "migrationSummary": {
            "identityChanged": bool(update_summary["identityChanged"]),
            "markdownMoved": bool(update_summary["markdownMoved"]),
            "oldPath": update_summary["oldPath"],
            "newPath": update_summary["newPath"],
            **update_summary["relatedChanges"],
        },
    }
