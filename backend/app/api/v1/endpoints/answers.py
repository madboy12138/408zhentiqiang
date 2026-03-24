from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.answer_service import list_answer_submissions, list_question_tags, submit_answer, upsert_question_tag
from app.services.service_errors import ServiceError

router = APIRouter()


class SubmitAnswerPayload(BaseModel):
    year: int
    question_id: int
    question_uid: str | None = None
    selected_option: str | None = None
    subjective_answer: str | None = None


class UpsertTagPayload(BaseModel):
    tag: str


@router.get("/tags")
def list_tags(user=Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return list_question_tags(db, user=user)


@router.put("/{question_id}/tag")
def upsert_tag(
    question_id: int,
    payload: UpsertTagPayload,
    year: int = Query(..., ge=2000, le=2100),
    question_uid: str | None = Query(default=None),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return upsert_question_tag(
            db,
            user=user,
            year=year,
            question_id=question_id,
            question_uid=question_uid,
            tag=payload.tag,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/submissions")
def list_submissions(
    year: int | None = Query(default=None, ge=2000, le=2100),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return list_answer_submissions(db, user=user, year=year)


@router.post("/submit")
def submit_answer_endpoint(
    payload: SubmitAnswerPayload,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return submit_answer(
            db,
            user=user,
            year=payload.year,
            question_id=payload.question_id,
            question_uid=payload.question_uid,
            selected_option=payload.selected_option,
            subjective_answer=payload.subjective_answer,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error
