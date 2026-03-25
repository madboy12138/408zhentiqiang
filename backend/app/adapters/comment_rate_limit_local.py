"""评论限流的本地实现。

当前版本直接基于 comments 表回查最近评论记录，用来承接频率限制和短时去重。
后续如需切 Redis，只需要保留同名接口并替换底层实现。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Comment
from app.services.comment_blocklist import DEDUPE_WINDOW_SECONDS, MAX_COMMENTS_PER_WINDOW, RATE_LIMIT_WINDOW_SECONDS
from app.services.comment_moderation import normalize_comment_content


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def check_comment_rate_limit(*, db: Session, user_id: int, thread_key: str, normalized_content: str) -> str | None:
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(seconds=RATE_LIMIT_WINDOW_SECONDS)
    dedupe_start = now - timedelta(seconds=DEDUPE_WINDOW_SECONDS)

    recent_comments = db.scalars(
        select(Comment)
        .where(
            Comment.user_id == user_id,
            Comment.created_at >= window_start,
        )
        .order_by(Comment.created_at.desc())
    ).all()

    if len(recent_comments) >= MAX_COMMENTS_PER_WINDOW:
        return "发送过于频繁，请稍后再试"

    recent_same_thread_comments = [
        comment
        for comment in recent_comments
        if _ensure_utc(comment.created_at) >= dedupe_start and (comment.question_uid == thread_key or comment.question_id == thread_key)
    ]
    for comment in recent_same_thread_comments:
        stored_normalized = normalize_comment_content(comment.content).detection_text
        if stored_normalized and stored_normalized == normalized_content:
            return "评论内容重复度过高，请补充有效信息后再发送"

    return None


def record_comment_submission(*, db: Session, user_id: int, thread_key: str, normalized_content: str, created_at: datetime) -> None:
    del db, user_id, thread_key, normalized_content, created_at
