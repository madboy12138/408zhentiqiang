from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.service_errors import ServiceError
from app.services.wrong_book_service import add_wrong_book, list_wrong_book, remove_wrong_book

router = APIRouter()


@router.get("")
def list_wrong_book_endpoint(user=Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return list_wrong_book(db, user=user)


@router.post("/{question_id}")
def add_wrong_book_endpoint(
    question_id: int,
    year: int = Query(..., ge=2000, le=2100),
    question_uid: str | None = Query(default=None),
    count: int = Query(1, ge=1, le=100000),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return add_wrong_book(
            db,
            user=user,
            year=year,
            question_id=question_id,
            question_uid=question_uid,
            count=count,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.delete("/{question_id}")
def remove_wrong_book_endpoint(
    question_id: int,
    year: int = Query(..., ge=2000, le=2100),
    question_uid: str | None = Query(default=None),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return remove_wrong_book(
            db,
            user=user,
            year=year,
            question_id=question_id,
            question_uid=question_uid,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error
