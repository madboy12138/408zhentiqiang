from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import User, WrongBookItem
from app.services.question_lookup import find_question_by_identity

router = APIRouter()


@router.get("")
def list_wrong_book(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    items = db.scalars(
        select(WrongBookItem)
        .where(WrongBookItem.user_id == user.id)
        .order_by(WrongBookItem.last_triggered_at.desc())
    ).all()

    return {
        "items": [
            {
                "questionUid": item.question_uid,
                "year": item.year,
                "questionId": item.question_id,
                "count": item.count,
                "lastTriggeredAt": int(item.last_triggered_at.replace(tzinfo=UTC).timestamp() * 1000),
            }
            for item in items
        ]
    }


@router.post("/{question_id}")
def add_wrong_book(
    question_id: int,
    year: int = Query(..., ge=2000, le=2100),
    question_uid: str | None = Query(default=None),
    count: int = Query(1, ge=1, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    question = find_question_by_identity(
        db,
        question_uid=question_uid,
        year=year,
        question_id=question_id,
    )
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")

    existing = db.scalar(
        select(WrongBookItem).where(
            WrongBookItem.user_id == user.id,
            WrongBookItem.question_uid == question.question_uid,
        )
    )

    now = datetime.now(UTC)
    if existing:
        existing.question_uid = question.question_uid
        existing.year = question.year
        existing.question_id = question.question_id
        existing.count = max(existing.count, count)
        existing.last_triggered_at = now
        db.add(existing)
    else:
        db.add(
            WrongBookItem(
                user_id=user.id,
                question_uid=question.question_uid,
                year=question.year,
                question_id=question.question_id,
                count=count,
                last_triggered_at=now,
            )
        )

    db.commit()
    return {"message": "ok", "questionUid": question.question_uid, "questionId": question.question_id, "year": question.year}


@router.delete("/{question_id}")
def remove_wrong_book(
    question_id: int,
    year: int = Query(..., ge=2000, le=2100),
    question_uid: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    question = find_question_by_identity(
        db,
        question_uid=question_uid,
        year=year,
        question_id=question_id,
    )

    if question:
        db.execute(
            delete(WrongBookItem).where(
                WrongBookItem.user_id == user.id,
                WrongBookItem.question_uid == question.question_uid,
            )
        )
    else:
        db.execute(
            delete(WrongBookItem).where(
                WrongBookItem.user_id == user.id,
                WrongBookItem.year == year,
                WrongBookItem.question_id == question_id,
            )
        )
    db.commit()
    return {
        "message": "ok",
        "questionUid": question.question_uid if question else str(question_uid or ""),
        "questionId": question.question_id if question else question_id,
        "year": question.year if question else year,
    }

