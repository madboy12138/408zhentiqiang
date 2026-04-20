from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.services.note_polish_service import polish_snippet
from app.services.user_note_service import CONTENT_MAX_BYTES, get_or_empty, upsert

router = APIRouter()


class NoteWriteIn(BaseModel):
    contentMarkdown: str = Field(default="")


class PolishIn(BaseModel):
    rawText: str = Field(..., min_length=1, max_length=2000)
    pointTitle: str | None = Field(default=None, max_length=200)


@router.get("")
def get_note_endpoint(
    examCode: str = Query(..., min_length=1),
    pointId: str = Query(..., min_length=1),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return get_or_empty(db, user=user, exam_code=examCode, point_id=pointId)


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
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail={
                "message": str(error),
                "maxBytes": CONTENT_MAX_BYTES,
            },
        ) from error


@router.post("/polish")
def polish_note_snippet_endpoint(
    body: PolishIn,
    user=Depends(get_current_user),  # noqa: ARG001 — 仅登录校验
) -> dict:
    return polish_snippet(raw_text=body.rawText, point_title=body.pointTitle)
