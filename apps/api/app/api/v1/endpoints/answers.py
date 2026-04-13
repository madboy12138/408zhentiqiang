from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.answer_service import list_answer_submissions, list_question_tags, submit_answer, upsert_question_tag
from app.services.service_errors import ServiceError

router = APIRouter()


class StrictPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SubmitAnswerPayload(StrictPayload):
    examCode: str
    questionUid: str
    selectedOption: str | None = None
    subjectiveAnswer: str | None = None


class UpsertTagPayload(StrictPayload):
    tag: str


@router.get("/tags")
def list_tags(
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return list_question_tags(db, user=user, exam_code=examCode)


@router.put("/{questionUid}/tag")
def upsert_tag(
    questionUid: str,
    payload: UpsertTagPayload,
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return upsert_question_tag(
            db,
            user=user,
            exam_code=examCode,
            question_uid=questionUid,
            tag=payload.tag,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/submissions")
def list_submissions(
    examCode: str = Query(..., min_length=1),
    year: int | None = Query(default=None, ge=2000, le=2100),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return list_answer_submissions(db, user=user, exam_code=examCode, year=year)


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
            exam_code=payload.examCode,
            question_uid=payload.questionUid,
            selected_option=payload.selectedOption,
            subjective_answer=payload.subjectiveAnswer,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error
