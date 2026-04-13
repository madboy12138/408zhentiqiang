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


def create_exam_stream_token(
    subject: str,
    *,
    user_id: int,
    channel: str,
    exam_code: str | None = None,
    session_id: int | None = None,
    year: int | None = None,
    expires_minutes: int | None = None,
) -> str:
    expire_delta = timedelta(minutes=expires_minutes or settings.exam_stream_token_expire_minutes)
    extra_payload = {
        "userId": int(user_id),
        "channel": str(channel or "").strip(),
    }
    if exam_code:
        extra_payload["examCode"] = str(exam_code or "").strip()
    if session_id:
        extra_payload["sessionId"] = int(session_id)
    if year:
        extra_payload["year"] = int(year)
    return create_token(subject, token_type="exam_stream", expire_delta=expire_delta, extra_payload=extra_payload)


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


def decode_token_payload(token: str, *, expected_type: str) -> dict:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("无效令牌") from exc

    token_type = str(payload.get("type") or "").strip()
    if token_type != expected_type:
        raise ValueError("令牌类型不匹配")

    subject = str(payload.get("sub") or "").strip()
    if not subject:
        raise ValueError("无效令牌")
    return payload


def decode_token_subject(token: str, *, expected_type: str) -> str:
    payload = decode_token_payload(token, expected_type=expected_type)
    return str(payload.get("sub") or "").strip()


def decode_access_token_subject(token: str) -> str:
    try:
        return decode_token_subject(token, expected_type="access")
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


def decode_exam_stream_token(token: str) -> dict:
    try:
        payload = decode_token_payload(token, expected_type="exam_stream")
    except ValueError as exc:
        raise ValueError("无效流式令牌") from exc

    channel = str(payload.get("channel") or "").strip()
    exam_code = str(payload.get("examCode") or "").strip()
    user_id = int(payload.get("userId") or 0)
    session_id = int(payload.get("sessionId") or 0)
    year = int(payload.get("year") or 0)
    if not channel or user_id <= 0:
        raise ValueError("无效流式令牌")
    if channel == "session_result" and session_id <= 0:
        raise ValueError("无效流式令牌")
    if channel == "landing_year" and (year <= 0 or not exam_code):
        raise ValueError("无效流式令牌")
    return {
        "subject": str(payload.get("sub") or "").strip(),
        "userId": user_id,
        "channel": channel,
        "examCode": exam_code or None,
        "sessionId": session_id or None,
        "year": year or None,
    }
