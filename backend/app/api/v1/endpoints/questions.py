from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Question

router = APIRouter()


@router.get("/years")
def list_question_years(db: Session = Depends(get_db)) -> dict:
    years = db.scalars(select(Question.year).distinct().order_by(Question.year.desc())).all()
    return {"years": years}


@router.get("")
def list_questions(
    year: int | None = Query(default=None),
    subject: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(Question)

    if year is not None:
        stmt = stmt.where(Question.year == year)

    if subject:
        stmt = stmt.where(Question.subject == subject)

    if keyword:
        like_keyword = f"%{keyword.strip()}%"
        stmt = stmt.where(Question.title.like(like_keyword) | Question.stem.like(like_keyword))

    stmt = stmt.order_by(Question.year.desc(), Question.question_id.asc()).limit(limit)
    items = db.scalars(stmt).all()

    return {
        "filters": {"year": year, "subject": subject, "keyword": keyword},
        "total": len(items),
        "items": [
            {
                "id": item.id,
                "dbId": item.id,
                "questionUid": item.question_uid,
                "year": item.year,
                "questionId": item.question_id,
                "type": item.type,
                "subject": item.subject,
                "title": item.title,
                "stem": item.stem,
                "analysis": item.analysis,
                "pointIds": item.point_ids,
                "options": item.options,
                "answer": item.answer,
                "subQuestions": item.sub_questions,
            }
            for item in items
        ],
    }


@router.get("/{question_id}")
def get_question(
    question_id: int,
    year: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(Question).where(Question.question_id == question_id)
    if year is not None:
        stmt = stmt.where(Question.year == year)
        item = db.scalar(stmt)
    else:
        item = db.scalar(stmt.order_by(Question.year.desc()))

    if not item:
        raise HTTPException(status_code=404, detail="题目不存在")

    return {
        "id": item.id,
        "dbId": item.id,
        "questionUid": item.question_uid,
        "year": item.year,
        "questionId": item.question_id,
        "type": item.type,
        "subject": item.subject,
        "title": item.title,
        "stem": item.stem,
        "analysis": item.analysis,
        "pointIds": item.point_ids,
        "options": item.options,
        "answer": item.answer,
        "subQuestions": item.sub_questions,
    }
