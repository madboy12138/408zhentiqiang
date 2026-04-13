from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.service_errors import ServiceError
from app.services.wrong_book_service import add_wrong_book, list_wrong_book, remove_wrong_book

router = APIRouter()


@router.get("")
def list_wrong_book_endpoint(
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return list_wrong_book(db, user=user, exam_code=examCode)


@router.post("/{questionUid}")
def add_wrong_book_endpoint(
    questionUid: str,
    examCode: str = Query(..., min_length=1),
    count: int = Query(1, ge=1, le=100000),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return add_wrong_book(
            db,
            user=user,
            exam_code=examCode,
            question_uid=questionUid,
            count=count,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.delete("/{questionUid}")
def remove_wrong_book_endpoint(
    questionUid: str,
    examCode: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return remove_wrong_book(
            db,
            user=user,
            exam_code=examCode,
            question_uid=questionUid,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error
