from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.knowledge_authoring import resolve_guide_for_selection

router = APIRouter()


@router.get("/resolve")
def resolve_guide(
    examCode: str = Query(..., min_length=1),
    section: str = Query(..., min_length=1),
    chapter_id: str = Query(default=""),
    point_id: str = Query(default=""),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return resolve_guide_for_selection(
            db,
            exam_code=examCode,
            section=section,
            chapter_id=chapter_id,
            point_id=point_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
