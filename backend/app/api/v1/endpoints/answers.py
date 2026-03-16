from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Question, User, UserAnswerSubmission, UserQuestionTag

router = APIRouter()
ALLOWED_TAGS = {"未做", "熟练", "模糊", "不会"}


class SubmitAnswerPayload(BaseModel):
    year: int
    question_id: int
    selected_option: str | None = None
    subjective_answer: str | None = None


class UpsertTagPayload(BaseModel):
    tag: str


def serialize_submission(item: UserAnswerSubmission, attempt_count: int) -> dict:
    submitted_at = item.submitted_at
    if submitted_at.tzinfo is None:
        submitted_at = submitted_at.replace(tzinfo=UTC)

    return {
        "id": item.id,
        "year": item.year,
        "questionId": item.question_id,
        "questionType": item.question_type,
        "selectedOption": item.selected_option,
        "subjectiveAnswer": item.subjective_answer,
        "isCorrect": item.is_correct,
        "attemptCount": attempt_count,
        "submittedAt": int(submitted_at.timestamp() * 1000),
    }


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


@router.get("/submissions")
def list_answer_submissions(
    year: int | None = Query(default=None, ge=2000, le=2100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(UserAnswerSubmission).where(UserAnswerSubmission.user_id == user.id)
    if year is not None:
        stmt = stmt.where(UserAnswerSubmission.year == year)

    submissions = db.scalars(
        stmt.order_by(UserAnswerSubmission.submitted_at.desc(), UserAnswerSubmission.id.desc())
    ).all()

    latest_by_key: dict[tuple[int, int], UserAnswerSubmission] = {}
    attempt_counts: dict[tuple[int, int], int] = {}
    for item in submissions:
        key = (item.year, item.question_id)
        attempt_counts[key] = attempt_counts.get(key, 0) + 1
        if key not in latest_by_key:
            latest_by_key[key] = item

    items = [
        serialize_submission(item, attempt_counts[(item.year, item.question_id)])
        for item in latest_by_key.values()
    ]
    items.sort(key=lambda entry: int(entry["submittedAt"]), reverse=True)

    return {"items": items}


@router.post("/submit")
def submit_answer(
    payload: SubmitAnswerPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    question = db.scalar(
        select(Question).where(
            Question.year == payload.year,
            Question.question_id == payload.question_id,
        )
    )
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")

    selected_option = str(payload.selected_option or "").strip()
    subjective_answer = str(payload.subjective_answer or "").strip()
    is_correct: bool | None = None

    if question.type == "choice":
        option_keys = {
            str(item.get("key") or "").strip()
            for item in question.options
            if isinstance(item, dict)
        }
        if not selected_option:
            raise HTTPException(status_code=400, detail="请选择答案")
        if selected_option not in option_keys:
            raise HTTPException(status_code=400, detail="选项不合法")
        subjective_answer = ""
        is_correct = selected_option == str(question.answer or "").strip()
    else:
        selected_option = ""
        if len(subjective_answer) > 5000:
            raise HTTPException(status_code=400, detail="主观题作答内容过长")

    submission = UserAnswerSubmission(
        user_id=user.id,
        year=payload.year,
        question_id=payload.question_id,
        question_type=question.type,
        selected_option=selected_option,
        subjective_answer=subjective_answer,
        is_correct=is_correct,
        submitted_at=datetime.now(UTC),
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    attempt_count = db.scalar(
        select(func.count())
        .select_from(UserAnswerSubmission)
        .where(
            UserAnswerSubmission.user_id == user.id,
            UserAnswerSubmission.year == payload.year,
            UserAnswerSubmission.question_id == payload.question_id,
        )
    ) or 0

    return serialize_submission(submission, int(attempt_count))
