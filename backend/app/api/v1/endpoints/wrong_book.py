from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token_subject
from app.db.session import get_db
from app.models import User, WrongBookItem

router = APIRouter()


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization:
        raise HTTPException(status_code=401, detail="未登录")

    prefix = "Bearer "
    if not authorization.startswith(prefix):
        raise HTTPException(status_code=401, detail="未登录")

    token = authorization[len(prefix) :].strip()
    if not token:
        raise HTTPException(status_code=401, detail="未登录")

    try:
        account = decode_access_token_subject(token)
    except ValueError:
        raise HTTPException(status_code=401, detail="登录状态已失效")

    user = db.scalar(select(User).where(User.account == account))
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")
    return user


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
    count: int = Query(1, ge=1, le=100000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    existing = db.scalar(
        select(WrongBookItem).where(
            WrongBookItem.user_id == user.id,
            WrongBookItem.year == year,
            WrongBookItem.question_id == question_id,
        )
    )

    now = datetime.now(UTC)
    if existing:
        existing.count = max(existing.count, count)
        existing.last_triggered_at = now
        db.add(existing)
    else:
        db.add(
            WrongBookItem(
                user_id=user.id,
                year=year,
                question_id=question_id,
                count=count,
                last_triggered_at=now,
            )
        )

    db.commit()
    return {"message": "ok", "questionId": question_id, "year": year}


@router.delete("/{question_id}")
def remove_wrong_book(
    question_id: int,
    year: int = Query(..., ge=2000, le=2100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    db.execute(
        delete(WrongBookItem).where(
            WrongBookItem.user_id == user.id,
            WrongBookItem.year == year,
            WrongBookItem.question_id == question_id,
        )
    )
    db.commit()
    return {"message": "ok", "questionId": question_id, "year": year}

