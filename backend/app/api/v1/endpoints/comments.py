from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.user_utils import resolve_user_avatar
from app.db.session import get_db
from app.models import Comment, CommentLike, User
from app.services.question_lookup import find_question_by_identity

router = APIRouter()


class CreateCommentPayload(BaseModel):
    questionUid: str | None = None
    questionId: str | int | None = None
    content: str
    parentId: int | None = None


def normalize_comment_thread_key(question_uid: str | None = None, question_id: str | int | None = None) -> str:
    normalized_uid = str(question_uid or "").strip()
    if normalized_uid:
        return normalized_uid

    normalized_id = str(question_id or "").strip()
    if normalized_id:
        return normalized_id

    raise HTTPException(status_code=400, detail="question_uid 或 questionId 至少提供一个")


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


@router.get("")
def list_comments(
    question_uid: str | None = Query(default=None),
    question_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    normalized_uid = str(question_uid or "").strip()
    thread_key = normalize_comment_thread_key(question_uid=question_uid, question_id=question_id)

    stmt = select(Comment).order_by(Comment.created_at.asc())
    if normalized_uid:
        stmt = stmt.where(Comment.question_uid == normalized_uid)
    else:
        stmt = stmt.where(Comment.question_id == thread_key)

    all_comments = db.scalars(stmt).all()

    if not all_comments:
        return {"items": []}

    user_rows = db.execute(
        select(User.id, User.name, User.account, User.avatar).where(User.id.in_({comment.user_id for comment in all_comments}))
    ).all()
    users_by_id = {
        user_id: {
            "name": name,
            "account": account,
            "avatar": avatar,
        }
        for user_id, name, account, avatar in user_rows
    }

    liked_ids = set(
        db.scalars(
            select(CommentLike.comment_id).where(
                CommentLike.user_id == user.id,
                CommentLike.comment_id.in_([comment.id for comment in all_comments]),
            )
        ).all()
    )

    parents = [comment for comment in all_comments if comment.parent_id is None]
    parent_map = {comment.id: comment for comment in parents}
    replies_by_parent: dict[int, list[Comment]] = {comment.id: [] for comment in parents}

    for comment in all_comments:
        if comment.parent_id is None:
            continue
        if comment.parent_id in replies_by_parent and parent_map.get(comment.parent_id):
            replies_by_parent[comment.parent_id].append(comment)

    def serialize(comment: Comment) -> dict:
        user_info = users_by_id.get(comment.user_id, {"name": "匿名用户", "account": f"user-{comment.user_id}", "avatar": ""})
        avatar_url = resolve_user_avatar(str(user_info["account"]), user_info.get("avatar"))
        return {
            "id": comment.id,
            "questionId": comment.question_id,
            "questionUid": comment.question_uid,
            "parentId": comment.parent_id,
            "username": user_info["name"],
            "avatar": avatar_url,
            "content": comment.content,
            "time": format_relative_time(comment.created_at),
            "likes": int(comment.likes_count or 0),
            "isLiked": comment.id in liked_ids,
            "isOwner": comment.user_id == user.id,
        }

    items = []
    for parent in sorted(parents, key=lambda entry: entry.created_at, reverse=True):
        payload = serialize(parent)
        payload["replies"] = [
            serialize(reply)
            for reply in sorted(replies_by_parent.get(parent.id, []), key=lambda entry: entry.created_at)
        ]
        items.append(payload)

    return {"items": items}


@router.post("")
def create_comment(
    payload: CreateCommentPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    question = None
    if str(payload.questionUid or "").strip():
        question = find_question_by_identity(db, question_uid=payload.questionUid)
        if not question:
            raise HTTPException(status_code=404, detail="题目不存在")

    thread_key = normalize_comment_thread_key(
        question_uid=payload.questionUid,
        question_id=payload.questionId,
    )
    content = str(payload.content or "").strip()

    if not content:
        raise HTTPException(status_code=400, detail="请输入评论内容")
    if len(content) > 1000:
        raise HTTPException(status_code=400, detail="评论内容过长")

    parent_id = payload.parentId
    if parent_id is not None:
        parent_stmt = select(Comment).where(Comment.id == parent_id)
        if question:
            parent_stmt = parent_stmt.where(Comment.question_uid == question.question_uid)
        else:
            parent_stmt = parent_stmt.where(Comment.question_id == thread_key)
        parent = db.scalar(parent_stmt)
        if not parent:
            raise HTTPException(status_code=404, detail="回复目标不存在")
        if parent.parent_id is not None:
            raise HTTPException(status_code=400, detail="仅支持回复主评论")

    comment = Comment(
        question_id=str(question.question_id) if question else thread_key,
        question_uid=question.question_uid if question else str(payload.questionUid or "").strip(),
        user_id=user.id,
        parent_id=parent_id,
        content=content,
        likes_count=0,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    return {
        "id": comment.id,
        "questionId": comment.question_id,
        "questionUid": comment.question_uid,
        "parentId": comment.parent_id,
        "username": user.name,
        "avatar": resolve_user_avatar(user.account, user.avatar),
        "content": comment.content,
        "time": format_relative_time(comment.created_at),
        "likes": 0,
        "isLiked": False,
        "isOwner": True,
        "replies": [],
    }


@router.post("/{comment_id}/like")
def toggle_like(
    comment_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    comment = db.scalar(select(Comment).where(Comment.id == comment_id))
    if not comment:
        raise HTTPException(status_code=404, detail="评论不存在")

    liked = db.scalar(
        select(CommentLike).where(
            CommentLike.comment_id == comment_id,
            CommentLike.user_id == user.id,
        )
    )

    if liked:
        db.execute(
            delete(CommentLike).where(
                CommentLike.comment_id == comment_id,
                CommentLike.user_id == user.id,
            )
        )
        comment.likes_count = max(0, int(comment.likes_count or 0) - 1)
        is_liked = False
    else:
        db.add(CommentLike(comment_id=comment_id, user_id=user.id))
        comment.likes_count = int(comment.likes_count or 0) + 1
        is_liked = True

    db.add(comment)
    db.commit()

    return {
        "commentId": comment_id,
        "likes": int(comment.likes_count or 0),
        "isLiked": is_liked,
    }


@router.delete("/{comment_id}")
def delete_comment(
    comment_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    comment = db.scalar(select(Comment).where(Comment.id == comment_id))
    if not comment:
        raise HTTPException(status_code=404, detail="评论不存在")

    if comment.user_id != user.id:
        raise HTTPException(status_code=403, detail="只能删除自己的评论")

    if comment.parent_id is None:
        reply_ids = db.scalars(select(Comment.id).where(Comment.parent_id == comment.id)).all()
        if reply_ids:
            db.execute(delete(CommentLike).where(CommentLike.comment_id.in_(reply_ids)))
            db.execute(delete(Comment).where(Comment.id.in_(reply_ids)))

    db.execute(delete(CommentLike).where(CommentLike.comment_id == comment.id))
    db.execute(delete(Comment).where(Comment.id == comment.id))
    db.commit()

    return {"commentId": comment_id, "message": "删除成功"}
