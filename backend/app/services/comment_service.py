"""题目评论服务。

评论线程允许以 `question_uid` 为主键挂接到题目，也兼容旧的 `question_id`
线程键。这里负责评论树读取、创建、点赞和删除时的约束校验。
"""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.adapters.comment_rate_limit_store import check_comment_rate_limit, record_comment_submission
from app.models import Comment, CommentLike, User
from app.services.comment_moderation import detect_comment_violation, normalize_comment_content
from app.services.comment_serializers import serialize_comment
from app.services.question_lookup import find_question_by_identity
from app.services.service_errors import AuthorizationError, NotFoundError, ValidationError


def normalize_comment_thread_key(question_uid: str | None = None, question_id: str | int | None = None) -> str:
    """归一化评论线程主键，优先使用 question_uid，旧链路再回退到 questionId。"""
    normalized_uid = str(question_uid or "").strip()
    if normalized_uid:
        return normalized_uid

    normalized_id = str(question_id or "").strip()
    if normalized_id:
        return normalized_id

    raise ValidationError("question_uid 或 questionId 至少提供一个")


def list_comments(
    db: Session,
    *,
    user: User,
    question_uid: str | None = None,
    question_id: str | None = None,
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

    # 查询结果是平铺的评论列表，这里再按父子关系重组为前端直接可消费的线程树。
    for comment in all_comments:
        if comment.parent_id is None:
            continue
        if comment.parent_id in replies_by_parent and parent_map.get(comment.parent_id):
            replies_by_parent[comment.parent_id].append(comment)

    def serialize_with_user(comment: Comment) -> dict:
        user_info = users_by_id.get(comment.user_id, {"name": "匿名用户", "account": f"user-{comment.user_id}", "avatar": ""})
        return serialize_comment(
            comment,
            user_name=str(user_info["name"]),
            user_account=str(user_info["account"]),
            user_avatar=user_info.get("avatar"),
            is_liked=comment.id in liked_ids,
            is_owner=comment.user_id == user.id,
        )

    items = []
    for parent in sorted(parents, key=lambda entry: entry.created_at, reverse=True):
        payload = serialize_with_user(parent)
        payload["replies"] = [
            serialize_with_user(reply)
            for reply in sorted(replies_by_parent.get(parent.id, []), key=lambda entry: entry.created_at)
        ]
        items.append(payload)

    return {"items": items}


def create_comment(
    db: Session,
    *,
    user: User,
    question_uid: str | None,
    question_id: str | int | None,
    content: str,
    parent_id: int | None = None,
) -> dict:
    question = None
    if str(question_uid or "").strip():
        question = find_question_by_identity(db, question_uid=question_uid)
        if not question:
            raise NotFoundError("题目不存在")

    thread_key = normalize_comment_thread_key(question_uid=question_uid, question_id=question_id)
    normalized_content = str(content or "").strip()
    if not normalized_content:
        raise ValidationError("请输入评论内容")
    if len(normalized_content) > 1000:
        raise ValidationError("评论内容过长")
    normalized_payload = normalize_comment_content(content)
    if not normalized_payload.display_text:
        raise ValidationError("请输入评论内容")

    violation_message = detect_comment_violation(normalized_payload)
    if violation_message:
        raise ValidationError(violation_message)

    rate_limit_message = check_comment_rate_limit(
        db=db,
        user_id=user.id,
        thread_key=thread_key,
        normalized_content=normalized_payload.detection_text,
    )
    if rate_limit_message:
        raise ValidationError(rate_limit_message)

    if parent_id is not None:
        # 当前只允许“回复主评论”，不支持继续回复回复，避免线程层级无限加深。
        parent_stmt = select(Comment).where(Comment.id == parent_id)
        if question:
            parent_stmt = parent_stmt.where(Comment.question_uid == question.question_uid)
        else:
            parent_stmt = parent_stmt.where(Comment.question_id == thread_key)
        parent = db.scalar(parent_stmt)
        if not parent:
            raise NotFoundError("回复目标不存在")
        if parent.parent_id is not None:
            raise ValidationError("仅支持回复主评论")

    comment = Comment(
        question_id=str(question.question_id) if question else thread_key,
        question_uid=question.question_uid if question else str(question_uid or "").strip(),
        user_id=user.id,
        parent_id=parent_id,
        content=normalized_payload.display_text,
        likes_count=0,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    record_comment_submission(
        db=db,
        user_id=user.id,
        thread_key=thread_key,
        normalized_content=normalized_payload.detection_text,
        created_at=comment.created_at,
    )

    payload = serialize_comment(
        comment,
        user_name=user.name,
        user_account=user.account,
        user_avatar=user.avatar,
        is_liked=False,
        is_owner=True,
    )
    payload["replies"] = []
    return payload


def toggle_like(db: Session, *, user: User, comment_id: int) -> dict:
    comment = db.scalar(select(Comment).where(Comment.id == comment_id))
    if not comment:
        raise NotFoundError("评论不存在")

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
        # 点赞关系和 likes_count 在同一个事务里翻转，保证接口返回值和数据库计数一致。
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


def delete_comment(db: Session, *, user: User, comment_id: int) -> dict:
    comment = db.scalar(select(Comment).where(Comment.id == comment_id))
    if not comment:
        raise NotFoundError("评论不存在")
    if comment.user_id != user.id:
        raise AuthorizationError("只能删除自己的评论")

    if comment.parent_id is None:
        # 删除主评论时顺带级联清掉其所有回复及对应点赞，避免留下悬空互动记录。
        reply_ids = db.scalars(select(Comment.id).where(Comment.parent_id == comment.id)).all()
        if reply_ids:
            db.execute(delete(CommentLike).where(CommentLike.comment_id.in_(reply_ids)))
            db.execute(delete(Comment).where(Comment.id.in_(reply_ids)))

    db.execute(delete(CommentLike).where(CommentLike.comment_id == comment.id))
    db.execute(delete(Comment).where(Comment.id == comment.id))
    db.commit()
    return {"commentId": comment_id, "message": "删除成功"}
