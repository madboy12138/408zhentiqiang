from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.question_query_service import get_question_detail, list_question_years, list_questions as list_questions_service
from app.services.service_errors import ServiceError

router = APIRouter()


@router.get("/years")
def list_question_years_endpoint(db: Session = Depends(get_db)) -> dict:
    return list_question_years(db)


@router.get("")
def list_questions(
    year: int | None = Query(default=None),
    subject: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> dict:
    return list_questions_service(db, year=year, subject=subject, keyword=keyword, limit=limit)


@router.get("/{question_id}")
def get_question(
    question_id: int,
    year: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_question_detail(db, question_id=question_id, year=year)
    except ServiceError as error:
        raise to_http_exception(error) from error
