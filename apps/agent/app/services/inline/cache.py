from __future__ import annotations

from datetime import UTC, timedelta

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import api_error
from app.core.time import now_utc
from app.models import IdempotencyKey


IDEMPOTENCY_ACTION = "inline_thread.post_user_message"


def get_cached_inline_response(db: Session, *, user_id: int, key) -> dict | None:
    if key is None:
        return None
    cached = db.scalar(select(IdempotencyKey).where(IdempotencyKey.key == key).with_for_update())
    if cached is None:
        return None
    if int(cached.user_id) != int(user_id):
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "idempotency_key_user_mismatch", "幂等键不属于当前用户")
    expires_at = cached.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at > now_utc():
        return cached.response_json
    db.delete(cached)
    db.flush()
    return None


def cache_inline_response(db: Session, *, user_id: int, key, response: dict) -> None:
    if key is None:
        return
    db.add(
        IdempotencyKey(
            key=key,
            user_id=user_id,
            action=IDEMPOTENCY_ACTION,
            response_json=response,
            status_code=200,
            expires_at=now_utc() + timedelta(seconds=int(settings.idempotency_ttl_seconds)),
        )
    )
