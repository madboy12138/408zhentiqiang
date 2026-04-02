"""评论限流存储抽象层。

该模块为评论频率限制提供稳定入口，当前默认走本地数据库实现；
后续接入 Redis 时，只需要替换 backend 的选择逻辑，不改评论主流程调用点。
"""

from __future__ import annotations

import os
from datetime import datetime

from sqlalchemy.orm import Session

from app.adapters import comment_rate_limit_local


def _get_backend():
    backend_name = os.getenv("COMMENT_RATE_LIMIT_BACKEND", "local").strip().lower()
    if backend_name == "redis":
        # 未来接入 Redis 时在这里切换到 redis backend。
        return comment_rate_limit_local
    return comment_rate_limit_local


def check_comment_rate_limit(*, db: Session, user_id: int, thread_key: str, normalized_content: str) -> str | None:
    backend = _get_backend()
    return backend.check_comment_rate_limit(
        db=db,
        user_id=user_id,
        thread_key=thread_key,
        normalized_content=normalized_content,
    )


def record_comment_submission(
    *, db: Session, user_id: int, thread_key: str, normalized_content: str, created_at: datetime
) -> None:
    backend = _get_backend()
    backend.record_comment_submission(
        db=db,
        user_id=user_id,
        thread_key=thread_key,
        normalized_content=normalized_content,
        created_at=created_at,
    )
