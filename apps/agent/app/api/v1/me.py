from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.core.security import CurrentUser, get_current_user

router = APIRouter()


class MeResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: int
    account: str
    email: str | None = None


@router.get("/me", response_model=MeResponse, response_model_exclude_none=True)
def read_me(current_user: CurrentUser = Depends(get_current_user)) -> MeResponse:
    return MeResponse(**current_user.model_dump())
