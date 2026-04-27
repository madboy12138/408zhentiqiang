from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from fastapi import status
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.cards.practice_question import PracticeQuestionSubmitPayload, build_practice_question_card
from app.cards.practice_summary import build_practice_summary_card
from app.core.config import settings
from app.core.errors import api_error
from app.core.time import now_utc
from app.generators.question import QuestionGenerator, QuestionSubmitPatchInput
from app.models import (
    LearningActivity,
    PlanTask,
    PracticeSession,
    Question,
    QuestionAttempt,
    Thread,
    UserKnowledgeState,
    WrongBookItem,
)
from app.services.plan.policy import evaluate_learning_activity, execute_policy_result
from app.services.practice_selection import select_practice_questions


def _normalize_selected(value: str) -> str:
    return str(value or "").strip().upper()


def _clamp(value: Decimal) -> Decimal:
    return min(max(value, Decimal("0.000")), Decimal("1.000")).quantize(Decimal("0.001"))


def _strategy_question_uids(session: PracticeSession) -> list[str]:
    strategy_json = session.strategy_json if isinstance(session.strategy_json, dict) else {}
    raw_uids = strategy_json.get("question_uids")
    if not isinstance(raw_uids, list):
        return []
    return [str(uid) for uid in raw_uids if str(uid)]


def _load_question(db: Session, *, question_uid: str) -> Question:
    question = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if question is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "practice_question_not_found", "练习题不存在")
    return question


def create_practice_session_for_thread(
    db: Session,
    *,
    user_id: int,
    thread: Thread,
    plan_task: PlanTask,
) -> PracticeSession:
    total_questions = int(settings.practice_questions_per_session)
    selection = select_practice_questions(
        db,
        user_id=user_id,
        plan_task=plan_task,
        total_questions=total_questions,
        recent_exclude_days=int(settings.practice_recent_exclude_days),
    )
    session = PracticeSession(
        user_id=user_id,
        thread_id=thread.id,
        plan_task_id=plan_task.id,
        section=str(plan_task.section or "").lower(),
        mode=settings.practice_default_mode,
        total_questions=total_questions,
        correct_count=0,
        total_time_ms=0,
        status="in_progress",
        strategy_json={
            "strategy": selection.strategy,
            "question_uids": [question.question_uid for question in selection.questions],
        },
    )
    plan_task.status = "in_progress"
    db.add(session)
    db.flush()
    return session


def get_practice_session_for_thread(db: Session, *, thread_id, user_id: int) -> PracticeSession:
    session = db.scalar(
        select(PracticeSession)
        .where(and_(PracticeSession.thread_id == thread_id, PracticeSession.user_id == user_id))
        .with_for_update()
    )
    if session is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "practice_session_not_found", "练习会话不存在")
    return session


def build_next_practice_question_card(db: Session, *, session: PracticeSession) -> dict | None:
    if session.status != "in_progress":
        return None

    answered_count = int(
        db.scalar(select(func.count()).select_from(QuestionAttempt).where(QuestionAttempt.session_id == session.id)) or 0
    )
    if answered_count >= int(session.total_questions):
        return None

    question_uids = _strategy_question_uids(session)
    if answered_count >= len(question_uids):
        raise api_error(status.HTTP_404_NOT_FOUND, "practice_question_not_found", "练习题不存在")

    question = _load_question(db, question_uid=question_uids[answered_count])
    return build_practice_question_card(session=session, question=question, sequence_number=answered_count + 1)


def _upsert_wrong_book(db: Session, *, user_id: int, question: Question, now: datetime) -> None:
    row = WrongBookItem(
        user_id=user_id,
        exam_code=question.exam_code,
        question_uid=question.question_uid,
        year=int(question.year),
        question_id=int(question.question_id),
        count=1,
        last_triggered_at=now,
        created_at=now,
        updated_at=now,
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        existing = db.scalar(
            select(WrongBookItem)
            .where(and_(WrongBookItem.user_id == user_id, WrongBookItem.question_uid == question.question_uid))
            .with_for_update()
        )
        if existing is None:
            raise
        existing.count = int(existing.count or 0) + 1
        existing.last_triggered_at = now
        existing.updated_at = now
        db.flush()


def _upsert_mastery(db: Session, *, user_id: int, question: Question, correct: bool, now: datetime) -> None:
    point_ids = [str(item).strip() for item in (question.point_ids or []) if str(item).strip()]
    confidence = Decimal("0.650")
    direction = Decimal("1") if correct else Decimal("-1")
    delta = Decimal("0.100") * direction * confidence

    for point_id in point_ids:
        initial_score = _clamp(Decimal("0.500") + delta)
        row = UserKnowledgeState(
            user_id=user_id,
            point_id=point_id,
            mastery_score=initial_score,
            confidence=confidence,
            last_activity_at=now,
            updated_at=now,
        )
        try:
            with db.begin_nested():
                db.add(row)
                db.flush()
        except IntegrityError:
            existing = db.scalar(
                select(UserKnowledgeState)
                .where(and_(UserKnowledgeState.user_id == user_id, UserKnowledgeState.point_id == point_id))
                .with_for_update()
            )
            if existing is None:
                raise
            existing.mastery_score = _clamp(Decimal(existing.mastery_score or 0) + delta)
            existing.confidence = max(Decimal(existing.confidence or 0), confidence).quantize(Decimal("0.001"))
            existing.last_activity_at = now
            existing.updated_at = now
            db.flush()


def _insert_attempt(
    db: Session,
    *,
    session: PracticeSession,
    user_id: int,
    question: Question,
    sequence_number: int,
    card_id: str,
    selected: str,
    correct: bool,
    time_spent_ms: int,
    now: datetime,
) -> None:
    attempt = QuestionAttempt(
        session_id=session.id,
        user_id=user_id,
        question_uid=question.question_uid,
        sequence_number=sequence_number,
        card_id=UUID(str(card_id)),
        user_answer={"selected": selected},
        correct=correct,
        time_spent_ms=int(time_spent_ms or 0),
        submitted_at=now,
    )
    try:
        with db.begin_nested():
            db.add(attempt)
            db.flush()
    except IntegrityError as exc:
        raise api_error(status.HTTP_409_CONFLICT, "card_state_invalid", "当前卡片状态不允许提交") from exc


@dataclass(frozen=True)
class PracticeSubmitResult:
    response_result: dict
    card_patch: dict
    follow_up_messages: list[list[dict]]
    follow_up_card_type_patches: list[tuple[str, dict]]


def _finish_session(
    db: Session,
    *,
    user_id: int,
    session: PracticeSession,
    now: datetime,
) -> tuple[dict, list[list[dict]], list[tuple[str, dict]], str | None]:
    session.status = "finished"
    session.finished_at = now

    wrong_question_uids = db.scalars(
        select(QuestionAttempt.question_uid)
        .where(and_(QuestionAttempt.session_id == session.id, QuestionAttempt.correct.is_(False)))
        .order_by(QuestionAttempt.sequence_number.asc())
    ).all()
    wrong_book_added = int(
        db.scalar(
            select(func.count())
            .select_from(QuestionAttempt)
            .where(and_(QuestionAttempt.session_id == session.id, QuestionAttempt.correct.is_(False)))
        )
        or 0
    )

    plan_task_title = None
    activity: LearningActivity | dict | None = None
    if session.plan_task_id is not None:
        plan_task = db.scalar(
            select(PlanTask)
            .where(and_(PlanTask.id == session.plan_task_id, PlanTask.user_id == user_id))
            .with_for_update()
        )
        if plan_task is not None:
            plan_task_title = plan_task.title
            activity = LearningActivity(
                user_id=user_id,
                type="practice_session",
                ref_type="plan_task",
                ref_id=str(plan_task.id),
                duration_ms=int(session.total_time_ms or 0),
                alignment="aligned",
                occurred_at=now,
            )
            db.add(activity)
            db.flush()
    if activity is None:
        activity = {
            "user_id": user_id,
            "type": "practice_session",
            "ref_type": "practice_session",
            "ref_id": str(session.id),
            "duration_ms": int(session.total_time_ms or 0),
            "alignment": "ad_hoc_far",
            "occurred_at": now,
        }

    wrong_question_uid_values = [str(uid) for uid in wrong_question_uids]
    total_questions = int(session.total_questions or 0)
    correct_count = int(session.correct_count or 0)
    policy_context = {}
    if total_questions > 0:
        policy_context = {
            "practice_result": {
                "session_id": str(session.id),
                "plan_task_id": str(session.plan_task_id) if session.plan_task_id else None,
                "plan_task_title": plan_task_title,
                "section": str(session.section or "").upper(),
                "correct": correct_count,
                "total": total_questions,
                "accuracy": round(correct_count / total_questions, 3),
                "wrong_question_uids": wrong_question_uid_values,
            }
        }
    policy_result = evaluate_learning_activity(
        db,
        user_id=user_id,
        activity=activity,
        context=policy_context,
    )
    policy_execution = execute_policy_result(db, user_id=user_id, result=policy_result)
    summary_card = build_practice_summary_card(
        session_id=str(session.id),
        plan_task_id=str(session.plan_task_id) if session.plan_task_id else None,
        plan_task_title=plan_task_title,
        correct=correct_count,
        total=total_questions,
        time_spent_ms=int(session.total_time_ms or 0),
        wrong_question_uids=wrong_question_uid_values,
        wrong_book_added=wrong_book_added,
        next_suggestion=policy_execution.summary_payload_patch.get("next_suggestion"),
        review_task_candidate=policy_execution.summary_payload_patch.get("review_task_candidate"),
    )
    patches = list(policy_execution.follow_up_card_type_patches)
    from app.services.review_service import maybe_sync_wrong_book_card_on_home

    wrong_book_patch = maybe_sync_wrong_book_card_on_home(
        db,
        user_id=user_id,
        recent_added_count=wrong_book_added,
    )
    if wrong_book_patch:
        patches.append(("wrong_book_card", wrong_book_patch))
    from app.services.plan.adjustment_center import sync_plan_adjustment_card_on_home

    adjustment_patch = sync_plan_adjustment_card_on_home(db, user_id=user_id)
    if adjustment_patch:
        patches.append(("plan_adjustment_card", adjustment_patch))
    return summary_card, policy_execution.follow_up_messages, patches, plan_task_title


def handle_practice_question_submit(
    db: Session,
    *,
    user_id: int,
    card_id: str,
    card: dict,
    payload: PracticeQuestionSubmitPayload,
) -> PracticeSubmitResult:
    now = now_utc()
    card_payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    session_id = str(card_payload.get("session_id") or "").strip()
    question_uid = str(card_payload.get("question_uid") or "").strip()
    sequence_number = int(card_payload.get("sequence_number") or 0)
    if not session_id or not question_uid or sequence_number <= 0:
        raise api_error(status.HTTP_404_NOT_FOUND, "practice_question_not_found", "练习题不存在")

    session = db.scalar(
        select(PracticeSession)
        .where(
            and_(
                PracticeSession.id == UUID(session_id),
                PracticeSession.user_id == user_id,
            )
        )
        .with_for_update()
    )
    if session is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "practice_session_not_found", "练习会话不存在")
    if session.status != "in_progress":
        raise api_error(status.HTTP_409_CONFLICT, "card_state_invalid", "当前卡片状态不允许提交")

    question_uids = _strategy_question_uids(session)
    if sequence_number > len(question_uids) or question_uids[sequence_number - 1] != question_uid:
        raise api_error(status.HTTP_404_NOT_FOUND, "practice_question_not_found", "练习题不存在")

    question = _load_question(db, question_uid=question_uid)
    selected = _normalize_selected(payload.selected)
    correct_answer = _normalize_selected(question.answer)
    correct = selected == correct_answer

    _insert_attempt(
        db,
        session=session,
        user_id=user_id,
        question=question,
        sequence_number=sequence_number,
        card_id=card_id,
        selected=selected,
        correct=correct,
        time_spent_ms=payload.time_spent_ms,
        now=now,
    )
    session.correct_count = int(session.correct_count or 0) + (1 if correct else 0)
    session.total_time_ms = int(session.total_time_ms or 0) + int(payload.time_spent_ms or 0)

    if not correct:
        _upsert_wrong_book(db, user_id=user_id, question=question, now=now)
    _upsert_mastery(db, user_id=user_id, question=question, correct=correct, now=now)

    card_patch = QuestionGenerator().generate_submit_patch(
        QuestionSubmitPatchInput(
            selected=selected,
            correct=correct,
            correct_answer=correct_answer,
            analysis=question.analysis,
            time_spent_ms=int(payload.time_spent_ms or 0),
            submitted_at=now,
        ),
        current_card=card,
    )

    next_card = build_next_practice_question_card(db, session=session)
    follow_up_messages: list[list[dict]] = []
    follow_up_patches: list[tuple[str, dict]] = []
    finished = False
    if next_card is not None:
        follow_up_messages.append([next_card])
    else:
        summary_card, policy_follow_up_messages, follow_up_patches, _plan_task_title = _finish_session(
            db,
            user_id=user_id,
            session=session,
            now=now,
        )
        follow_up_messages.append([summary_card])
        follow_up_messages.extend(policy_follow_up_messages)
        finished = True

    return PracticeSubmitResult(
        response_result={
            "session_id": str(session.id),
            "question_uid": question.question_uid,
            "selected": selected,
            "correct": correct,
            "finished": finished,
        },
        card_patch=card_patch,
        follow_up_messages=follow_up_messages,
        follow_up_card_type_patches=follow_up_patches,
    )
