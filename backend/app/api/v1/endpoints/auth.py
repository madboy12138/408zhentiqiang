from datetime import datetime, timedelta, timezone
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token_subject, hash_password, verify_password
from app.db.session import get_db
from app.models import User

router = APIRouter()
RESET_CODE_TTL_SECONDS = 600
reset_code_store: dict[str, tuple[str, datetime]] = {}


class LoginPayload(BaseModel):
    account: str
    password: str


class RegisterPayload(BaseModel):
    account: str
    password: str
    name: str | None = None


class RequestResetCodePayload(BaseModel):
    account: str


class ResetPasswordPayload(BaseModel):
    account: str
    code: str
    new_password: str


class UpdateAvatarPayload(BaseModel):
    avatar: str = ""


class DeleteAccountPayload(BaseModel):
    password: str


def validate_credentials(account: str, password: str) -> tuple[str, str]:
    normalized_account = str(account or "").strip()
    normalized_password = str(password or "")

    if not normalized_account or not normalized_password:
        raise HTTPException(status_code=400, detail="请输入账号和密码")

    if len(normalized_password) < 6:
        raise HTTPException(status_code=400, detail="密码至少 6 位")

    return normalized_account, normalized_password


def normalize_account(account: str) -> str:
    normalized = str(account or "").strip()
    if not normalized:
        raise HTTPException(status_code=400, detail="请输入账号")
    return normalized


def build_avatar_url(seed: str) -> str:
    normalized = str(seed or "user").strip() or "user"
    return f"https://api.dicebear.com/7.x/thumbs/svg?seed={normalized}"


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


def serialize_user(user: User) -> dict:
    avatar = str(user.avatar or "").strip() or build_avatar_url(user.account)
    return {
        "id": f"u-{user.id}",
        "account": user.account,
        "name": user.name,
        "avatar": avatar,
    }


@router.post("/register")
def register(payload: RegisterPayload, db: Session = Depends(get_db)) -> dict:
    account, password = validate_credentials(payload.account, payload.password)
    exists = db.scalar(select(User).where(User.account == account))
    if exists:
        raise HTTPException(status_code=409, detail="账号已存在")

    name = str(payload.name or account).strip() or account
    user = User(account=account, name=name, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=user.account)
    return {
        "accessToken": token,
        "refreshToken": "mock-refresh-token",
        "user": serialize_user(user),
    }


@router.post("/login")
def login(payload: LoginPayload, db: Session = Depends(get_db)) -> dict:
    account, password = validate_credentials(payload.account, payload.password)
    user = db.scalar(select(User).where(User.account == account))

    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="账号或密码错误")

    token = create_access_token(subject=user.account)
    return {
        "accessToken": token,
        "refreshToken": "mock-refresh-token",
        "user": serialize_user(user),
    }


@router.put("/profile/avatar")
def update_avatar(payload: UpdateAvatarPayload, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    avatar = str(payload.avatar or "").strip()
    if avatar and len(avatar) > 512:
        raise HTTPException(status_code=400, detail="头像地址过长")

    user.avatar = avatar
    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "头像已更新",
        "user": serialize_user(user),
    }


@router.post("/account/delete")
def delete_account(payload: DeleteAccountPayload, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    password = str(payload.password or "")
    if not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="密码错误")

    db.delete(user)
    db.commit()

    return {"message": "账号已注销"}


@router.post("/refresh")
def refresh() -> dict:
    return {"message": "TODO: refresh token", "accessToken": "mock-token-new"}


@router.post("/request-reset-code")
def request_reset_code(payload: RequestResetCodePayload, db: Session = Depends(get_db)) -> dict:
    account = normalize_account(payload.account)
    user = db.scalar(select(User).where(User.account == account))
    if not user:
        raise HTTPException(status_code=404, detail="账号不存在")

    code = f"{secrets.randbelow(1000000):06d}"
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=RESET_CODE_TTL_SECONDS)
    reset_code_store[account] = (code, expires_at)

    response: dict[str, str | int] = {
        "message": "验证码已生成",
        "expiresInSeconds": RESET_CODE_TTL_SECONDS,
    }
    if settings.env == "dev":
        response["devCode"] = code
    return response


@router.post("/reset-password")
def reset_password(payload: ResetPasswordPayload, db: Session = Depends(get_db)) -> dict:
    account = normalize_account(payload.account)
    code = str(payload.code or "").strip()
    _, new_password = validate_credentials(account, payload.new_password)

    if not code:
        raise HTTPException(status_code=400, detail="请输入验证码")

    user = db.scalar(select(User).where(User.account == account))
    if not user:
        raise HTTPException(status_code=404, detail="账号不存在")

    cached = reset_code_store.get(account)
    if not cached:
        raise HTTPException(status_code=400, detail="请先获取验证码")

    cached_code, expires_at = cached
    if datetime.now(timezone.utc) > expires_at:
        reset_code_store.pop(account, None)
        raise HTTPException(status_code=400, detail="验证码已过期，请重新获取")

    if code != cached_code:
        raise HTTPException(status_code=400, detail="验证码错误")

    user.password_hash = hash_password(new_password)
    db.add(user)
    db.commit()
    reset_code_store.pop(account, None)

    return {"message": "密码重置成功，请使用新密码登录"}
