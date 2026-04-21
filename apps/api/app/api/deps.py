from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token_subject
from app.db.session import get_db
from app.models import User


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization:
        raise HTTPException(status_code=401, detail="未登录")

    prefix = "Bearer "
    if not authorization.startswith(prefix):
        raise HTTPException(status_code=401, detail="未登录")

    token = authorization[len(prefix) :].strip()
    if not token:
        raise HTTPException(status_code=401, detail="未登录")

    try:
        account = decode_access_token_subject(token)
    except ValueError:
        raise HTTPException(status_code=401, detail="登录状态已失效")

    user = db.scalar(select(User).where(User.account == account))
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")
    return user


def get_current_user_optional(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    if not authorization:
        return None

    prefix = "Bearer "
    if not authorization.startswith(prefix):
        return None

    token = authorization[len(prefix) :].strip()
    if not token:
        return None

    try:
        account = decode_access_token_subject(token)
    except ValueError:
        return None

    return db.scalar(select(User).where(User.account == account))


def ensure_admin_user(user: User) -> User:
    if str(getattr(user, "role", "user")) != "admin":
        raise HTTPException(status_code=403, detail="当前账号没有后台权限")
    return user


def get_current_admin_user(
    user: User = Depends(get_current_user),
) -> User:
    return ensure_admin_user(user)
