from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import and_, cast, exists, func, select
from sqlalchemy.dialects.postgresql import JSONB, array
from sqlalchemy.orm import Session

from app.models import PlanTask, Question, QuestionAttempt


STRATEGY_BY_POINTS = "plan_aligned_by_points"
STRATEGY_BY_SECTION = "plan_aligned_by_section"
STRATEGY_RELAXED = "plan_aligned_relaxed"


@dataclass(frozen=True)
class PracticeSelection:
    questions: list[Question]
    strategy: str


def _error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail={"code": "plan_task_not_practicable", "message": "题库无法生成单选题练习"},
    )


def _point_ids(value) -> set[str]:
    if not isinstance(value, list):
        return set()
    return {str(item).strip() for item in value if str(item).strip()}


def _intersects(left: set[str], right) -> bool:
    if not left or not isinstance(right, list):
        return False
    return bool(left.intersection(_point_ids(right)))


def _recent_question_uids(db: Session, *, user_id: int, recent_exclude_days: int) -> set[str]:
    if recent_exclude_days <= 0:
        return set()
    cutoff = datetime.now(UTC) - timedelta(days=recent_exclude_days)
    return set(
        db.scalars(
            select(QuestionAttempt.question_uid).where(
                and_(QuestionAttempt.user_id == user_id, QuestionAttempt.submitted_at >= cutoff)
            )
        ).all()
    )


def _append_unique(target: list[Question], pool: list[Question], *, limit: int) -> None:
    seen = {item.question_uid for item in target}
    for question in pool:
        if question.question_uid in seen:
            continue
        target.append(question)
        seen.add(question.question_uid)
        if len(target) >= limit:
            return


def _without_recent(questions: list[Question], recent_uids: set[str]) -> list[Question]:
    if not recent_uids:
        return questions
    return [question for question in questions if question.question_uid not in recent_uids]


def _question_order(statement):
    return statement.order_by(Question.year.desc(), Question.question_id.asc(), Question.question_uid.asc())


def _shuffle_questions(questions: list[Question]) -> list[Question]:
    shuffled = list(questions)
    random.shuffle(shuffled)
    return shuffled


def _bind_dialect_name(db: Session) -> str:
    bind = db.get_bind()
    return str(getattr(bind.dialect, "name", "") or "") if bind is not None else ""


def _single_choice_query():
    return select(Question).where(Question.answer_type == "single_choice")


def _point_pool(db: Session, *, point_ids: set[str]) -> list[Question]:
    if not point_ids:
        return []

    sorted_point_ids = sorted(point_ids)
    dialect_name = _bind_dialect_name(db)
    statement = _single_choice_query()
    if dialect_name == "postgresql":
        statement = statement.where(cast(Question.point_ids, JSONB).op("?|")(array(sorted_point_ids)))
    elif dialect_name == "sqlite":
        point_item = func.json_each(Question.point_ids).table_valued("value").alias("point_item")
        statement = statement.where(
            exists(select(1).select_from(point_item).where(point_item.c.value.in_(sorted_point_ids)))
        )
    else:
        questions = db.scalars(_question_order(statement)).all()
        return [question for question in questions if _intersects(point_ids, question.point_ids)]

    return db.scalars(_question_order(statement)).all()


def _section_pool(db: Session, *, section: str) -> list[Question]:
    if not section:
        return []
    return db.scalars(_question_order(_single_choice_query().where(func.lower(Question.section) == section))).all()


def select_practice_questions(
    db: Session,
    *,
    user_id: int,
    plan_task: PlanTask,
    total_questions: int,
    recent_exclude_days: int,
) -> PracticeSelection:
    if total_questions <= 0:
        raise _error()

    section = str(plan_task.section or "").strip().lower()
    point_ids = _point_ids(plan_task.point_ids)
    point_pool = _shuffle_questions(_point_pool(db, point_ids=point_ids))
    section_pool = _shuffle_questions(_section_pool(db, section=section))
    if not point_pool and not section_pool:
        raise _error()

    recent_uids = _recent_question_uids(db, user_id=user_id, recent_exclude_days=recent_exclude_days)

    selected: list[Question] = []
    strategy = STRATEGY_BY_SECTION
    if point_pool:
        _append_unique(selected, _without_recent(point_pool, recent_uids), limit=total_questions)
        strategy = STRATEGY_BY_POINTS
        if len(selected) >= total_questions:
            return PracticeSelection(questions=selected[:total_questions], strategy=strategy)

    before_section = len(selected)
    _append_unique(selected, _without_recent(section_pool, recent_uids), limit=total_questions)
    if len(selected) >= total_questions:
        strategy = STRATEGY_BY_SECTION if before_section < total_questions else strategy
        return PracticeSelection(questions=selected[:total_questions], strategy=strategy)

    _append_unique(selected, point_pool, limit=total_questions)
    _append_unique(selected, section_pool, limit=total_questions)
    if len(selected) >= total_questions:
        return PracticeSelection(questions=selected[:total_questions], strategy=STRATEGY_RELAXED)

    raise _error()
