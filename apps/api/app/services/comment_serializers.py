from datetime import UTC, datetime

from app.core.user_utils import resolve_user_avatar
from app.models import Comment


def format_relative_time(created_at: datetime) -> str:
    timestamp = created_at
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)

    seconds = max(0, int((datetime.now(UTC) - timestamp).total_seconds()))
    if seconds < 60:
        return "刚刚"

    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}分钟前"

    hours = minutes // 60
    if hours < 24:
        return f"{hours}小时前"

    days = hours // 24
    return f"{days}天前"


def serialize_comment(comment: Comment, *, user_name: str, user_account: str, user_avatar: str | None, is_liked: bool, is_owner: bool) -> dict:
    return {
        "id": comment.id,
        "examCode": comment.exam_code,
        "questionId": comment.question_id,
        "questionUid": comment.question_uid,
        "parentId": comment.parent_id,
        "username": user_name,
        "avatar": resolve_user_avatar(user_account, user_avatar),
        "content": comment.content,
        "time": format_relative_time(comment.created_at),
        "likes": int(comment.likes_count or 0),
        "isLiked": is_liked,
        "isOwner": is_owner,
    }
