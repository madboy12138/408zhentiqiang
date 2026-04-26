from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from redis import Redis
from redis.exceptions import RedisError

from app.core.config import settings


class SessionStateError(RuntimeError):
    pass


class ImmersionLock(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user_id: int = Field(gt=0)
    card_id: str = Field(min_length=1, max_length=128)
    thread_id: str | None = Field(default=None, max_length=128)
    card_type: str = Field(default="question_card", min_length=1, max_length=64)
    reason: str = Field(default="question_immersive", min_length=1, max_length=128)
    source: str | None = Field(default=None, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("card_id", "thread_id", mode="before")
    @classmethod
    def normalize_ids(cls, value):
        if value is None:
            return None
        return str(value)


@dataclass(frozen=True)
class SessionState:
    redis: Redis
    namespace: str = "kaoyan-agent"
    immersion_lock_ttl_seconds: int = settings.immersion_lock_ttl_seconds

    @classmethod
    def from_url(
        cls,
        redis_url: str | None = None,
        *,
        namespace: str = "kaoyan-agent",
        immersion_lock_ttl_seconds: int | None = None,
    ) -> "SessionState":
        return cls(
            redis=get_redis_client(redis_url),
            namespace=namespace,
            immersion_lock_ttl_seconds=(
                int(immersion_lock_ttl_seconds)
                if immersion_lock_ttl_seconds is not None
                else int(settings.immersion_lock_ttl_seconds)
            ),
        )

    def ping(self) -> bool:
        try:
            return bool(self.redis.ping())
        except RedisError as exc:
            raise SessionStateError("Redis ping failed") from exc

    def immersion_key(self, user_id: int) -> str:
        resolved_user_id = int(user_id)
        if resolved_user_id <= 0:
            raise ValueError("user_id must be positive")
        return f"{self.namespace}:immersion_lock:{resolved_user_id}"

    def set_immersion_lock(self, lock: ImmersionLock | dict, *, ttl_seconds: int | None = None) -> ImmersionLock:
        parsed = lock if isinstance(lock, ImmersionLock) else ImmersionLock.model_validate(lock)
        ttl = int(ttl_seconds if ttl_seconds is not None else self.immersion_lock_ttl_seconds)
        if ttl <= 0:
            raise ValueError("ttl_seconds must be positive")
        payload = parsed.model_dump(mode="json", exclude_none=True)
        try:
            self.redis.set(self.immersion_key(parsed.user_id), json.dumps(payload, ensure_ascii=False), ex=ttl)
        except RedisError as exc:
            raise SessionStateError("Failed to set immersion lock") from exc
        return parsed

    def get_immersion_lock(self, user_id: int) -> ImmersionLock | None:
        try:
            raw = self.redis.get(self.immersion_key(user_id))
        except RedisError as exc:
            raise SessionStateError("Failed to read immersion lock") from exc
        if raw is None:
            return None
        try:
            data = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else str(raw))
            return ImmersionLock.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise SessionStateError("Invalid immersion lock payload") from exc

    def clear_immersion_lock(self, user_id: int) -> bool:
        try:
            return bool(self.redis.delete(self.immersion_key(user_id)))
        except RedisError as exc:
            raise SessionStateError("Failed to clear immersion lock") from exc

    def immersion_lock_ttl(self, user_id: int) -> int:
        try:
            return int(self.redis.ttl(self.immersion_key(user_id)))
        except RedisError as exc:
            raise SessionStateError("Failed to read immersion lock ttl") from exc


def get_redis_client(redis_url: str | None = None) -> Redis:
    return Redis.from_url(
        redis_url or settings.redis_url,
        decode_responses=False,
        socket_connect_timeout=float(settings.redis_connect_timeout_seconds),
        socket_timeout=float(settings.redis_socket_timeout_seconds),
    )


def get_session_state() -> SessionState:
    return SessionState.from_url(settings.redis_url)
