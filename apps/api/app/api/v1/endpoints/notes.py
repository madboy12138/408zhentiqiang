from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.user_note_service import (
    SEARCH_MAX_HITS,
    SEARCH_MAX_KEYWORD_LEN,
    get_or_empty,
    save_note_image,
    search_notes,
    upsert,
)
from app.services.service_errors import ServiceError

router = APIRouter()


class NoteWriteIn(BaseModel):
    contentMarkdown: str = Field(default="")


@router.get("")
def get_note_endpoint(
    examCode: str = Query(..., min_length=1),
    pointId: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return get_or_empty(db, user=user, exam_code=examCode, point_id=pointId)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.put("")
def put_note_endpoint(
    body: NoteWriteIn,
    examCode: str = Query(..., min_length=1),
    pointId: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return upsert(
            db,
            user=user,
            exam_code=examCode,
            point_id=pointId,
            content_markdown=body.contentMarkdown,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.get("/search")
def search_notes_endpoint(
    examCode: str = Query(..., min_length=1),
    keyword: str = Query(..., min_length=1, max_length=SEARCH_MAX_KEYWORD_LEN),
    limit: int = Query(default=SEARCH_MAX_HITS, ge=1, le=SEARCH_MAX_HITS),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return search_notes(
            db,
            user=user,
            exam_code=examCode,
            keyword=keyword,
            limit=limit,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/upload-image")
def upload_note_image_endpoint(
    file: UploadFile = File(...),
    user=Depends(get_current_user),
) -> dict:
    try:
        return save_note_image(user=user, file=file)
    except ServiceError as error:
        raise to_http_exception(error) from error
