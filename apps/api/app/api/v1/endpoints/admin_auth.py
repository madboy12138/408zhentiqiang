from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.core.security import create_access_token, verify_password
from app.core.user_utils import serialize_user
from app.db.session import get_db
from app.models import User

router = APIRouter()


class AdminLoginPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account: str
    password: str


def validate_admin_credentials(account: str, password: str) -> tuple[str, str]:
    normalized_account = str(account or "").strip()
    normalized_password = str(password or "")

    if not normalized_account or not normalized_password:
        raise HTTPException(status_code=400, detail="请输入管理员账号和密码")

    return normalized_account, normalized_password


@router.post("/login")
def admin_login(payload: AdminLoginPayload, db: Session = Depends(get_db)) -> dict:
    account, password = validate_admin_credentials(payload.account, payload.password)
    user = db.scalar(select(User).where(User.account == account))
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    if str(user.role) != "admin":
        raise HTTPException(status_code=403, detail="当前账号无管理台权限")

    return {
        "accessToken": create_access_token(subject=user.account),
        "user": serialize_user(user),
    }


@router.get("/me")
def admin_me(user: User = Depends(get_current_admin_user)) -> dict:
    return {"user": serialize_user(user)}
