"""认证与账号维护服务。

这里集中处理注册、登录、刷新令牌、找回密码、头像与资料更新，以及账号注销。
核心原则是：会话签发依赖用户当前密码指纹，用户敏感信息变化后旧刷新令牌自然失效。
"""

from datetime import datetime, timedelta, timezone
import secrets
import time

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.adapters.avatar_storage import remove_managed_avatar_file, remove_saved_avatar_path, store_avatar_bytes
from app.adapters.reset_code_store import delete_reset_code, load_reset_code, save_reset_code
from app.core.config import settings
from app.core.security import (
    build_refresh_fingerprint,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.models import User
from app.services.auth_serializers import (
    serialize_auth_success,
    serialize_message,
    serialize_refresh_success,
    serialize_reset_code_response,
    serialize_user_update,
)
from app.services.service_errors import AuthenticationError, ConflictError, NotFoundError, ValidationError


RESET_CODE_TTL_SECONDS = 600
SQLITE_LOCK_RETRY_ATTEMPTS = 6
SQLITE_LOCK_RETRY_BASE_DELAY_SECONDS = 0.5


def is_sqlite_lock_error(error: Exception) -> bool:
    return "database is locked" in str(error).lower()


def validate_credentials(account: str, password: str) -> tuple[str, str]:
    """校验账号密码的基础输入格式。"""
    normalized_account = str(account or "").strip()
    normalized_password = str(password or "")

    if not normalized_account or not normalized_password:
        raise ValidationError("请输入账号和密码")
    if len(normalized_password) < 6:
        raise ValidationError("密码至少 6 位")
    return normalized_account, normalized_password


def normalize_account(account: str) -> str:
    normalized = str(account or "").strip()
    if not normalized:
        raise ValidationError("请输入账号")
    return normalized


def validate_profile_name(name: str) -> str:
    normalized = str(name or "").strip()
    if not normalized:
        raise ValidationError("昵称不能为空")
    if len(normalized) > 32:
        raise ValidationError("昵称不能超过 32 个字符")
    return normalized


def normalize_avatar(avatar: str) -> str:
    normalized = str(avatar or "").strip()
    if normalized and len(normalized) > 512:
        raise ValidationError("头像地址过长")
    return normalized


def issue_auth_tokens(user: User) -> tuple[str, str]:
    # refresh token 的指纹基于当前 password_hash 生成，
    # 一旦用户重置密码，旧 refresh token 就会自动作废。
    access_token = create_access_token(subject=user.account)
    refresh_token = create_refresh_token(
        subject=user.account,
        refresh_fingerprint=build_refresh_fingerprint(user.password_hash),
    )
    return access_token, refresh_token


def register_user(db: Session, *, account: str, password: str, name: str | None = None) -> dict:
    normalized_account, normalized_password = validate_credentials(account, password)
    resolved_name = str(name or normalized_account).strip() or normalized_account
    password_hash = hash_password(normalized_password)
    user = None

    for attempt in range(SQLITE_LOCK_RETRY_ATTEMPTS):
        exists = db.scalar(select(User).where(User.account == normalized_account))
        if exists:
            raise ConflictError("账号已存在")

        user = User(account=normalized_account, name=resolved_name, password_hash=password_hash)
        db.add(user)
        try:
            db.commit()
            db.refresh(user)
            break
        except OperationalError as error:
            db.rollback()
            if not is_sqlite_lock_error(error) or attempt == SQLITE_LOCK_RETRY_ATTEMPTS - 1:
                raise
            time.sleep(SQLITE_LOCK_RETRY_BASE_DELAY_SECONDS * (attempt + 1))

    access_token, refresh_token = issue_auth_tokens(user)
    return serialize_auth_success(user, access_token, refresh_token)


def login_user(db: Session, *, account: str, password: str) -> dict:
    normalized_account, normalized_password = validate_credentials(account, password)
    user = db.scalar(select(User).where(User.account == normalized_account))
    if not user or not verify_password(normalized_password, user.password_hash):
        raise AuthenticationError("账号或密码错误")
    access_token, refresh_token = issue_auth_tokens(user)
    return serialize_auth_success(user, access_token, refresh_token)


def update_user_profile(db: Session, *, user: User, name: str, avatar: str) -> dict:
    previous_avatar = str(user.avatar or "")
    normalized_avatar = normalize_avatar(avatar)
    user.name = validate_profile_name(name)
    user.avatar = normalized_avatar
    db.add(user)
    db.commit()
    db.refresh(user)
    if previous_avatar != normalized_avatar:
        # 只有头像地址真的发生变化时才清理旧托管文件，避免误删当前引用。
        remove_managed_avatar_file(previous_avatar)
    return serialize_user_update("个人资料已更新", user)


def update_user_avatar(db: Session, *, user: User, avatar: str) -> dict:
    previous_avatar = str(user.avatar or "")
    normalized_avatar = normalize_avatar(avatar)
    user.avatar = normalized_avatar
    db.add(user)
    db.commit()
    db.refresh(user)
    if previous_avatar != normalized_avatar:
        remove_managed_avatar_file(previous_avatar)
    return serialize_user_update("头像已更新", user)


def upload_user_avatar(
    db: Session,
    *,
    user: User,
    request_base_url: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> dict:
    previous_avatar = str(user.avatar or "")
    try:
        # 文件先落盘，再写数据库；如果数据库提交失败，要把新文件一起回滚删除。
        saved_avatar = store_avatar_bytes(
            user_id=user.id,
            request_base_url=request_base_url,
            filename=filename,
            content_type=content_type,
            content=content,
        )
    except ValueError as error:
        raise ValidationError(str(error)) from error

    user.avatar = saved_avatar.url
    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except Exception:
        remove_saved_avatar_path(saved_avatar.path)
        raise

    if previous_avatar != user.avatar:
        remove_managed_avatar_file(previous_avatar)

    return serialize_user_update("头像已上传并保存", user)


def delete_user_account(db: Session, *, user: User, password: str) -> dict:
    if not verify_password(str(password or ""), user.password_hash):
        raise AuthenticationError("密码错误")

    avatar_to_remove = str(user.avatar or "")
    db.delete(user)
    db.commit()
    remove_managed_avatar_file(avatar_to_remove)
    return serialize_message("账号已注销")


def refresh_access_token(db: Session, *, refresh_token: str) -> dict:
    normalized_token = str(refresh_token or "").strip()
    if not normalized_token:
        raise AuthenticationError("缺少刷新令牌")

    try:
        account, fingerprint = decode_refresh_token(normalized_token)
    except ValueError as error:
        raise AuthenticationError("登录状态已失效，请重新登录") from error

    user = db.scalar(select(User).where(User.account == account))
    if not user:
        raise AuthenticationError("用户不存在")

    # 刷新时重新比对密码指纹，确保改密、重置密码等敏感动作会立即踢掉旧会话。
    expected_fingerprint = build_refresh_fingerprint(user.password_hash)
    if fingerprint != expected_fingerprint:
        raise AuthenticationError("登录状态已失效，请重新登录")

    access_token, next_refresh_token = issue_auth_tokens(user)
    return serialize_refresh_success(access_token, next_refresh_token)


def request_password_reset_code(db: Session, *, account: str) -> dict:
    normalized_account = normalize_account(account)
    user = db.scalar(select(User).where(User.account == normalized_account))
    if not user:
        raise NotFoundError("账号不存在")

    # 当前项目把验证码放在本地 reset_code_store 中；开发环境才回显 devCode，
    # 方便联调，生产环境则保持为空。
    code = f"{secrets.randbelow(1000000):06d}"
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=RESET_CODE_TTL_SECONDS)
    save_reset_code(normalized_account, code, expires_at)

    return serialize_reset_code_response(
        "验证码已生成",
        RESET_CODE_TTL_SECONDS,
        dev_code=code if settings.env == "dev" else "",
    )


def reset_password(db: Session, *, account: str, code: str, new_password: str) -> dict:
    normalized_account = normalize_account(account)
    normalized_code = str(code or "").strip()
    _, validated_password = validate_credentials(normalized_account, new_password)

    if not normalized_code:
        raise ValidationError("请输入验证码")

    user = db.scalar(select(User).where(User.account == normalized_account))
    if not user:
        raise NotFoundError("账号不存在")

    cached = load_reset_code(normalized_account)
    if not cached:
        raise ValidationError("请先获取验证码")
    if datetime.now(timezone.utc) > cached.expires_at:
        # 过期验证码会立刻清理，避免旧验证码继续占用缓存并干扰后续流程。
        delete_reset_code(normalized_account)
        raise ValidationError("验证码已过期，请重新获取")
    if normalized_code != cached.code:
        raise ValidationError("验证码错误")

    user.password_hash = hash_password(validated_password)
    db.add(user)
    db.commit()
    delete_reset_code(normalized_account)
    return serialize_message("密码重置成功，请使用新密码登录")
