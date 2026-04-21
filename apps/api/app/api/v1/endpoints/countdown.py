from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional
from app.db.session import get_db
from app.models.user import User
from app.services.countdown_service import build_countdown_payload, serialize_countdown

router = APIRouter()


@router.get("")
def get_exam_countdown(
    examCode: str = Query(..., min_length=1),
    user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> dict:
    payload = build_countdown_payload(db, exam_code=examCode, user=user)
    if payload is None:
        raise HTTPException(status_code=404, detail="尚未配置该考试的日期")
    return serialize_countdown(payload)
