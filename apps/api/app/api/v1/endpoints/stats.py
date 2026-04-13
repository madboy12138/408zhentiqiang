from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.services.learning_stats_service import build_overview_stats

router = APIRouter()


@router.get("/overview")
def overview_stats(
    examCode: str = Query(..., min_length=1),
    year: int | None = Query(default=None, ge=2000, le=2100),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return build_overview_stats(db, user=user, exam_code=examCode, year=year)
