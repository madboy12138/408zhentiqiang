"""错题本服务。

这里负责错题本的增删查，并把所有操作都统一收口到 `question_uid` 维度，
避免同一道题因为年份/题号迁移而在用户错题本里出现重复记录。
"""

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import User, WrongBookItem
from app.services.question_lookup import find_question_by_identity
from app.services.service_errors import NotFoundError
from app.services.wrong_book_serializers import serialize_wrong_book_item, serialize_wrong_book_result


def list_wrong_book(db: Session, *, user: User) -> dict:
    items = db.scalars(
        select(WrongBookItem)
        .where(WrongBookItem.user_id == user.id)
        .order_by(WrongBookItem.last_triggered_at.desc())
    ).all()
    return {"items": [serialize_wrong_book_item(item) for item in items]}


def add_wrong_book(
    db: Session,
    *,
    user: User,
    year: int,
    question_id: int,
    question_uid: str | None,
    count: int,
) -> dict:
    question = find_question_by_identity(db, question_uid=question_uid, year=year, question_id=question_id)
    if not question:
        raise NotFoundError("题目不存在")

    existing = db.scalar(
        select(WrongBookItem).where(
            WrongBookItem.user_id == user.id,
            WrongBookItem.question_uid == question.question_uid,
        )
    )

    now = datetime.now(UTC)
    if existing:
        # 已存在时只更新身份信息、时间和更大的累计次数，
        # 这样重复加入错题本不会冲掉之前更高的触发统计。
        existing.question_uid = question.question_uid
        existing.year = question.year
        existing.question_id = question.question_id
        existing.count = max(existing.count, count)
        existing.last_triggered_at = now
        db.add(existing)
    else:
        db.add(
            WrongBookItem(
                user_id=user.id,
                question_uid=question.question_uid,
                year=question.year,
                question_id=question.question_id,
                count=count,
                last_triggered_at=now,
            )
        )

    db.commit()
    return serialize_wrong_book_result(
        question_uid=question.question_uid,
        question_id=question.question_id,
        year=question.year,
    )


def remove_wrong_book(
    db: Session,
    *,
    user: User,
    year: int,
    question_id: int,
    question_uid: str | None,
) -> dict:
    question = find_question_by_identity(db, question_uid=question_uid, year=year, question_id=question_id)
    if question:
        # 优先按 question_uid 删除，确保题目迁移后仍能命中同一条错题记录。
        db.execute(
            delete(WrongBookItem).where(
                WrongBookItem.user_id == user.id,
                WrongBookItem.question_uid == question.question_uid,
            )
        )
        resolved_question_uid = question.question_uid
        resolved_question_id = question.question_id
        resolved_year = question.year
    else:
        # 旧数据兜底：如果题目已不存在，仍允许按调用方提供的 year/question_id 清理残留记录。
        db.execute(
            delete(WrongBookItem).where(
                WrongBookItem.user_id == user.id,
                WrongBookItem.year == year,
                WrongBookItem.question_id == question_id,
            )
        )
        resolved_question_uid = str(question_uid or "")
        resolved_question_id = question_id
        resolved_year = year

    db.commit()
    return serialize_wrong_book_result(
        question_uid=resolved_question_uid,
        question_id=resolved_question_id,
        year=resolved_year,
    )
