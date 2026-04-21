from __future__ import annotations

from datetime import UTC, datetime

from fastapi import Depends, Header, HTTPException, status
from jose import JWTError, jwt
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import User


class CurrentUser(BaseModel):
    user_id: int
    account: str
    email: str | None = None


def _auth_error(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": code, "message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise _auth_error("missing_token", "缺少访问令牌")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise _auth_error("missing_token", "缺少访问令牌")
    return token.strip()


def decode_access_claims(token: str) -> dict:
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        message = str(exc).lower()
        if "expired" in message:
            raise _auth_error("token_expired", "访问令牌已过期") from exc
        raise _auth_error("invalid_token", "无效访问令牌") from exc

    token_type = str(claims.get("type") or "").strip()
    if token_type != "access":
        raise _auth_error("wrong_token_type", "令牌类型不匹配")

    subject = str(claims.get("sub") or "").strip()
    if not subject:
        raise _auth_error("invalid_token", "无效访问令牌")

    exp = claims.get("exp")
    if isinstance(exp, (int, float)):
        if datetime.fromtimestamp(float(exp), tz=UTC) <= datetime.now(UTC):
            raise _auth_error("token_expired", "访问令牌已过期")

    return claims


def get_current_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
    db: Session = Depends(get_db, use_cache=False),
) -> CurrentUser:
    token = _extract_bearer_token(authorization)
    claims = decode_access_claims(token)
    account = str(claims.get("sub") or "").strip()

    user = db.scalar(select(User).where(User.account == account))
    if not user:
        raise _auth_error("user_not_found", "账号不存在")

    return CurrentUser(
        user_id=int(user.id),
        account=user.account,
        email=user.email,
    )
