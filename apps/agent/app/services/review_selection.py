from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Question, UserKnowledgeState, WrongBookItem


STRATEGY_SRS_DUE_TODAY = "srs_due_today"


@dataclass(frozen=True)
class ReviewSelection:
    strategy: str
    items: list[WrongBookItem]
    skipped_item_ids: list[int]
    open_count: int
    due_count: int


def now_utc() -> datetime:
    return datetime.now(UTC)


def review_interval_days(review_count: int) -> int:
    intervals = [int(item) for item in (settings.review_intervals_days or [1, 2, 4, 7, 15])]
    if not intervals:
        intervals = [1, 2, 4, 7, 15]
    index = min(max(int(review_count or 0), 0), len(intervals) - 1)
    return intervals[index]


def count_open_review_items(db: Session, *, user_id: int) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(WrongBookItem)
            .where(
                and_(
                    WrongBookItem.user_id == user_id,
                    WrongBookItem.mastered.is_(False),
                    WrongBookItem.removed_at.is_(None),
                )
            )
        )
        or 0
    )


def count_due_review_items(db: Session, *, user_id: int, now: datetime | None = None) -> int:
    resolved_now = now or now_utc()
    return int(
        db.scalar(
            select(func.count())
            .select_from(WrongBookItem)
            .join(Question, Question.question_uid == WrongBookItem.question_uid)
            .where(
                and_(
                    WrongBookItem.user_id == user_id,
                    WrongBookItem.mastered.is_(False),
                    WrongBookItem.removed_at.is_(None),
                    WrongBookItem.next_review_at.is_not(None),
                    WrongBookItem.next_review_at <= resolved_now,
                    Question.answer_type == "single_choice",
                )
            )
        )
        or 0
    )


def list_due_review_item_ids(
    db: Session,
    *,
    user_id: int,
    now: datetime | None = None,
    limit: int = 3,
) -> list[str]:
    resolved_now = now or now_utc()
    rows = db.scalars(
        select(WrongBookItem.id)
        .join(Question, Question.question_uid == WrongBookItem.question_uid)
        .where(
            and_(
                WrongBookItem.user_id == user_id,
                WrongBookItem.mastered.is_(False),
                WrongBookItem.removed_at.is_(None),
                WrongBookItem.next_review_at.is_not(None),
                WrongBookItem.next_review_at <= resolved_now,
                Question.answer_type == "single_choice",
            )
        )
        .order_by(WrongBookItem.next_review_at.asc())
        .limit(int(limit))
    ).all()
    return [str(row) for row in rows]


def _question_map(db: Session, *, question_uids: list[str]) -> dict[str, Question]:
    if not question_uids:
        return {}
    rows = db.scalars(select(Question).where(Question.question_uid.in_(question_uids))).all()
    return {row.question_uid: row for row in rows}


def _has_mastery_skip(db: Session, *, user_id: int, question: Question) -> bool:
    point_ids = [str(item).strip() for item in (question.point_ids or []) if str(item).strip()]
    if not point_ids:
        return False
    max_score = db.scalar(
        select(func.max(UserKnowledgeState.mastery_score)).where(
            and_(UserKnowledgeState.user_id == user_id, UserKnowledgeState.point_id.in_(point_ids))
        )
    )
    if max_score is None:
        return False
    return Decimal(str(max_score)) >= Decimal(str(settings.review_mastery_skip_threshold))


def select_review_items(
    db: Session,
    *,
    user_id: int,
    total_questions: int,
    now: datetime | None = None,
) -> ReviewSelection:
    resolved_now = now or now_utc()
    open_count = count_open_review_items(db, user_id=user_id)
    due_count = count_due_review_items(db, user_id=user_id, now=resolved_now)
    limit = max(1, min(int(total_questions or 10), 50))

    candidates = db.scalars(
        select(WrongBookItem)
        .join(Question, Question.question_uid == WrongBookItem.question_uid)
        .where(
            and_(
                WrongBookItem.user_id == user_id,
                WrongBookItem.mastered.is_(False),
                WrongBookItem.removed_at.is_(None),
                WrongBookItem.next_review_at.is_not(None),
                WrongBookItem.next_review_at <= resolved_now,
                Question.answer_type == "single_choice",
            )
        )
        .order_by(WrongBookItem.manual_flag.desc(), WrongBookItem.next_review_at.asc(), WrongBookItem.id.asc())
        .limit(limit)
        .with_for_update()
    ).all()

    questions_by_uid = _question_map(db, question_uids=[item.question_uid for item in candidates])
    selected: list[WrongBookItem] = []
    skipped: list[int] = []
    for item in candidates:
        question = questions_by_uid.get(item.question_uid)
        if question is not None and _has_mastery_skip(db, user_id=user_id, question=question):
            item.next_review_at = resolved_now + timedelta(days=review_interval_days(int(item.review_count or 0)))
            item.updated_at = resolved_now
            skipped.append(int(item.id))
            continue
        selected.append(item)

    return ReviewSelection(
        strategy=STRATEGY_SRS_DUE_TODAY,
        items=selected,
        skipped_item_ids=skipped,
        open_count=open_count,
        due_count=due_count,
    )
