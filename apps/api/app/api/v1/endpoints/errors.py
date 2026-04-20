from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.services.error_aggregation_service import DEFAULT_RECENT_LIMIT, list_errors_by_point

router = APIRouter()


@router.get("/by-point")
def list_errors_by_point_endpoint(
    examCode: str = Query(..., min_length=1),
    pointId: str = Query(..., min_length=1),
    limit: int = Query(DEFAULT_RECENT_LIMIT, ge=1, le=50),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return list_errors_by_point(
        db,
        user=user,
        exam_code=examCode,
        point_id=pointId,
        limit=limit,
    )
