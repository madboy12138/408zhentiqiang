from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token_subject
from app.db.session import get_db
from app.models import User, UserQuestionTag

router = APIRouter()
ALLOWED_TAGS = {"未做", "熟练", "模糊", "不会"}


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


class SubmitAnswerPayload(BaseModel):
    question_id: int
    selected_option: str | None = None


class UpsertTagPayload(BaseModel):
    tag: str


@router.get("/tags")
def list_question_tags(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    items = db.scalars(
        select(UserQuestionTag)
        .where(UserQuestionTag.user_id == user.id)
        .order_by(UserQuestionTag.updated_at.desc())
    ).all()

    return {
        "items": [
            {
                "year": item.year,
                "questionId": item.question_id,
                "tag": item.tag,
            }
            for item in items
        ]
    }


@router.put("/{question_id}/tag")
def upsert_question_tag(
    question_id: int,
    payload: UpsertTagPayload,
    year: int = Query(..., ge=2000, le=2100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    tag = str(payload.tag or "").strip()
    if tag not in ALLOWED_TAGS:
        raise HTTPException(status_code=400, detail="标签不合法")

    if tag == "未做":
        db.execute(
            delete(UserQuestionTag).where(
                UserQuestionTag.user_id == user.id,
                UserQuestionTag.year == year,
                UserQuestionTag.question_id == question_id,
            )
        )
        db.commit()
        return {"message": "ok", "year": year, "questionId": question_id, "tag": tag}

    existing = db.scalar(
        select(UserQuestionTag).where(
            UserQuestionTag.user_id == user.id,
            UserQuestionTag.year == year,
            UserQuestionTag.question_id == question_id,
        )
    )

    if existing:
        existing.tag = tag
        db.add(existing)
    else:
        db.add(
            UserQuestionTag(
                user_id=user.id,
                year=year,
                question_id=question_id,
                tag=tag,
            )
        )

    db.commit()
    return {"message": "ok", "year": year, "questionId": question_id, "tag": tag}


@router.post("/submit")
def submit_answer(payload: SubmitAnswerPayload) -> dict:
    return {
        "message": "TODO: validate answer + persist logs",
        "questionId": payload.question_id,
        "selectedOption": payload.selected_option,
        "isCorrect": None,
    }
