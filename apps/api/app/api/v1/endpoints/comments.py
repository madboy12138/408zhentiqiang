from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.comment_service import create_comment, delete_comment, list_comments, toggle_like
from app.services.service_errors import ServiceError

router = APIRouter()


class CreateCommentPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    examCode: str
    questionUid: str
    content: str
    parentId: int | None = None


@router.get("")
def list_comments_endpoint(
    examCode: str = Query(..., min_length=1),
    questionUid: str | None = Query(default=None),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return list_comments(db, user=user, exam_code=examCode, question_uid=questionUid)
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
            exam_code=payload.examCode,
            question_uid=payload.questionUid,
            content=payload.content,
            parent_id=payload.parentId,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/{commentId}/like")
def toggle_like_endpoint(
    commentId: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return toggle_like(db, user=user, comment_id=commentId)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.delete("/{commentId}")
def delete_comment_endpoint(
    commentId: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return delete_comment(db, user=user, comment_id=commentId)
    except ServiceError as error:
        raise to_http_exception(error) from error
