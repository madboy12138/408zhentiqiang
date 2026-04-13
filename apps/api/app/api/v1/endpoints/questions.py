from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.question_query_service import (
    get_question_detail,
    list_question_years,
    list_questions as list_questions_service,
    list_questions_by_uids,
)
from app.services.service_errors import ServiceError

router = APIRouter()


class StrictPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BatchQuestionPayload(StrictPayload):
    examCode: str = Field(..., min_length=1)
    questionUids: list[str] = Field(..., min_length=1, max_length=200)


@router.get("/years")
def list_question_years_endpoint(
    examCode: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
) -> dict:
    return list_question_years(db, exam_code=examCode)


@router.get("")
def list_questions(
    examCode: str = Query(..., min_length=1),
    year: int | None = Query(default=None),
    section: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    return list_questions_service(db, exam_code=examCode, year=year, section=section, keyword=keyword, limit=limit)


@router.post("/batch")
def batch_questions(payload: BatchQuestionPayload, db: Session = Depends(get_db)) -> dict:
    return list_questions_by_uids(db, exam_code=payload.examCode, question_uids=payload.questionUids)


@router.get("/{questionId}")
def get_question(
    questionId: int,
    examCode: str = Query(..., min_length=1),
    year: int = Query(...),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_question_detail(db, exam_code=examCode, question_id=questionId, year=year)
    except ServiceError as error:
        raise to_http_exception(error) from error
