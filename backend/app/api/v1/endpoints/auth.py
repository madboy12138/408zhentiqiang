from datetime import datetime, timedelta, timezone
from pathlib import Path
import secrets
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.core.user_utils import serialize_user
from app.db.session import get_db
from app.models import User

router = APIRouter()
RESET_CODE_TTL_SECONDS = 600
reset_code_store: dict[str, tuple[str, datetime]] = {}
backend_root = Path(__file__).resolve().parents[4]
upload_root = (backend_root / settings.upload_root).resolve()
avatar_upload_root = (upload_root / settings.avatar_upload_dir).resolve()
avatar_upload_route_prefix = f"/{settings.upload_root}/{settings.avatar_upload_dir}/"
ALLOWED_AVATAR_CONTENT_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
ALLOWED_AVATAR_EXTENSIONS = {extension: content_type for content_type, extension in ALLOWED_AVATAR_CONTENT_TYPES.items()}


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


class UpdateProfilePayload(BaseModel):
    name: str = ""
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


def validate_profile_name(name: str) -> str:
    normalized = str(name or "").strip()
    if not normalized:
        raise HTTPException(status_code=400, detail="昵称不能为空")
    if len(normalized) > 32:
        raise HTTPException(status_code=400, detail="昵称不能超过 32 个字符")
    return normalized


def normalize_avatar(avatar: str) -> str:
    normalized = str(avatar or "").strip()
    if normalized and len(normalized) > 512:
        raise HTTPException(status_code=400, detail="头像地址过长")
    return normalized


def ensure_avatar_upload_dir() -> None:
    avatar_upload_root.mkdir(parents=True, exist_ok=True)


def is_valid_image_payload(extension: str, content: bytes) -> bool:
    if extension == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if extension in {".jpg", ".jpeg"}:
        return content.startswith(b"\xff\xd8\xff")
    if extension == ".gif":
        return content.startswith((b"GIF87a", b"GIF89a"))
    if extension == ".webp":
        return content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    return False


def build_uploaded_avatar_url(request: Request, filename: str) -> str:
    return f"{str(request.base_url).rstrip('/')}{avatar_upload_route_prefix}{filename}"


def remove_managed_avatar_file(avatar: str | None) -> None:
    normalized = str(avatar or "").strip()
    if not normalized:
        return

    parsed = urlparse(normalized)
    if not parsed.path.startswith(avatar_upload_route_prefix):
        return

    candidate = (backend_root / parsed.path.lstrip("/")).resolve()
    try:
        candidate.relative_to(avatar_upload_root)
    except ValueError:
        return

    if candidate.is_file():
        candidate.unlink(missing_ok=True)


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


@router.put("/profile")
def update_profile(payload: UpdateProfilePayload, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    previous_avatar = str(user.avatar or "")
    normalized_avatar = normalize_avatar(payload.avatar)
    user.name = validate_profile_name(payload.name)
    user.avatar = normalized_avatar
    db.add(user)
    db.commit()
    db.refresh(user)
    if previous_avatar != normalized_avatar:
        remove_managed_avatar_file(previous_avatar)

    return {
        "message": "个人资料已更新",
        "user": serialize_user(user),
    }


@router.put("/profile/avatar")
def update_avatar(payload: UpdateAvatarPayload, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    previous_avatar = str(user.avatar or "")
    normalized_avatar = normalize_avatar(payload.avatar)
    user.avatar = normalized_avatar
    db.add(user)
    db.commit()
    db.refresh(user)
    if previous_avatar != normalized_avatar:
        remove_managed_avatar_file(previous_avatar)

    return {
        "message": "头像已更新",
        "user": serialize_user(user),
    }


@router.post("/profile/avatar/upload")
async def upload_avatar(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    content_type = str(file.content_type or "").lower()
    extension = ALLOWED_AVATAR_CONTENT_TYPES.get(content_type)
    if not extension:
        raw_suffix = Path(str(file.filename or "")).suffix.lower()
        extension = ".jpg" if raw_suffix == ".jpeg" else raw_suffix
        if extension not in ALLOWED_AVATAR_EXTENSIONS:
            extension = ""
    if not extension:
        raise HTTPException(status_code=400, detail="仅支持 PNG、JPG、WebP、GIF 图片")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="上传文件不能为空")
    if len(content) > settings.avatar_upload_max_bytes:
        raise HTTPException(status_code=400, detail="头像图片不能超过 2MB")
    if not is_valid_image_payload(extension, content):
        raise HTTPException(status_code=400, detail="上传的文件不是有效图片")

    ensure_avatar_upload_dir()
    previous_avatar = str(user.avatar or "")
    filename = f"user-{user.id}-{secrets.token_hex(8)}{extension}"
    target = avatar_upload_root / filename
    target.write_bytes(content)

    user.avatar = build_uploaded_avatar_url(request, filename)
    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except Exception:
        target.unlink(missing_ok=True)
        raise

    if previous_avatar != user.avatar:
        remove_managed_avatar_file(previous_avatar)

    return {
        "message": "头像已上传并保存",
        "user": serialize_user(user),
    }


@router.post("/account/delete")
def delete_account(payload: DeleteAccountPayload, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    password = str(payload.password or "")
    if not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="密码错误")

    avatar_to_remove = str(user.avatar or "")
    db.delete(user)
    db.commit()
    remove_managed_avatar_file(avatar_to_remove)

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
