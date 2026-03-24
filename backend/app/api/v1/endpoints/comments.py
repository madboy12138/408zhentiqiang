from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.comment_service import create_comment, delete_comment, list_comments, toggle_like
from app.services.service_errors import ServiceError

router = APIRouter()


class CreateCommentPayload(BaseModel):
    questionUid: str | None = None
    questionId: str | int | None = None
    content: str
    parentId: int | None = None


@router.get("")
def list_comments_endpoint(
    question_uid: str | None = Query(default=None),
    question_id: str | None = Query(default=None),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return list_comments(db, user=user, question_uid=question_uid, question_id=question_id)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("")
def create_comment_endpoint(
    payload: CreateCommentPayload,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return create_comment(
            db,
            user=user,
            question_uid=payload.questionUid,
            question_id=payload.questionId,
            content=payload.content,
            parent_id=payload.parentId,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/{comment_id}/like")
def toggle_like_endpoint(
    comment_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return toggle_like(db, user=user, comment_id=comment_id)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.delete("/{comment_id}")
def delete_comment_endpoint(
    comment_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return delete_comment(db, user=user, comment_id=comment_id)
    except ServiceError as error:
        raise to_http_exception(error) from error
