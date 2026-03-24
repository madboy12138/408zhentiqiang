from datetime import UTC, datetime, timedelta
import hashlib
import hmac
import secrets

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)


def create_token(
    subject: str,
    *,
    token_type: str,
    expire_delta: timedelta,
    extra_payload: dict | None = None,
) -> str:
    issued_at = datetime.now(UTC)
    expire_at = issued_at + expire_delta
    payload = {
        "sub": subject,
        "type": token_type,
        "iat": issued_at,
        "exp": expire_at,
        "jti": secrets.token_urlsafe(12),
    }
    if extra_payload:
        payload.update(extra_payload)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(subject: str, expires_minutes: int | None = None) -> str:
    expire_delta = timedelta(minutes=expires_minutes or settings.access_token_expire_minutes)
    return create_token(subject, token_type="access", expire_delta=expire_delta)


def build_refresh_fingerprint(password_hash: str) -> str:
    digest = hmac.new(
        settings.secret_key.encode("utf-8"),
        str(password_hash or "").encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest


def create_refresh_token(subject: str, *, refresh_fingerprint: str, expires_days: int | None = None) -> str:
    expire_delta = timedelta(days=expires_days or settings.refresh_token_expire_days)
    return create_token(
        subject,
        token_type="refresh",
        expire_delta=expire_delta,
        extra_payload={"fp": refresh_fingerprint},
    )


def decode_token_subject(token: str, *, expected_type: str, allow_legacy_access: bool = False) -> str:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("无效令牌") from exc

    token_type = str(payload.get("type") or "").strip()
    if token_type:
        if token_type != expected_type:
            raise ValueError("令牌类型不匹配")
    elif not (allow_legacy_access and expected_type == "access"):
        raise ValueError("令牌类型不匹配")

    subject = str(payload.get("sub") or "").strip()
    if not subject:
        raise ValueError("无效令牌")
    return subject


def decode_access_token_subject(token: str) -> str:
    try:
        return decode_token_subject(token, expected_type="access", allow_legacy_access=True)
    except ValueError as exc:
        raise ValueError("无效访问令牌") from exc


def decode_refresh_token(token: str) -> tuple[str, str]:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("无效刷新令牌") from exc

    token_type = str(payload.get("type") or "").strip()
    if token_type != "refresh":
        raise ValueError("无效刷新令牌")

    subject = str(payload.get("sub") or "").strip()
    fingerprint = str(payload.get("fp") or "").strip()
    if not subject or not fingerprint:
        raise ValueError("无效刷新令牌")
    return subject, fingerprint
