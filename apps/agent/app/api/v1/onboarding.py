from __future__ import annotations

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.security import CurrentUser, get_current_user
from app.db.session import get_db
from app.services.plan_service import ensure_skip_to_plan_card, submit_plan_generation


router = APIRouter()


@router.post("/onboarding/skip-to-plan")
def skip_to_plan(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    user_id = current_user.user_id
    plan_card, card_id, generation_id = ensure_skip_to_plan_card(db, user_id=user_id)
    db.commit()

    submit_plan_generation(
        user_id=user_id,
        card_id=card_id,
        generation_id=generation_id,
        diagnostic_test_id=None,
    )

    return JSONResponse(status_code=status.HTTP_200_OK, content={"plan_card": plan_card})
