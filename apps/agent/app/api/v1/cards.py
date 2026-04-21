from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Body, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.security import CurrentUser, get_current_user
from app.db.session import get_db
from app.services.card_service import CardActionCommand, execute_card_action


router = APIRouter()


class CardActionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    card_id: UUID
    action_id: str = Field(min_length=1)
    payload: dict = Field(default_factory=dict)
    idempotency_key: UUID


@router.post("/cards/action")
def post_card_action(
    payload: CardActionRequest = Body(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    status_code, response = execute_card_action(
        db,
        user_id=current_user.user_id,
        command=CardActionCommand(
            card_id=payload.card_id,
            action_id=payload.action_id,
            payload=payload.payload,
            idempotency_key=payload.idempotency_key,
        ),
    )
    return JSONResponse(status_code=status_code, content=response)
