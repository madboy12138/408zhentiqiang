from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.cards.review_question import ReviewQuestionSubmitPayload, build_review_question_card
from app.cards.review_summary import build_review_summary_card
from app.cards.wrong_book_card import WRONG_BOOK_CARD_TYPE, build_wrong_book_card, build_wrong_book_card_patch
from app.core.config import settings
from app.core.errors import api_error
from app.core.ids import coerce_uuid
from app.core.time import now_utc
from app.generators.question import QuestionGenerator, QuestionSubmitPatchInput
from app.models import (
    LearningActivity,
    PlanTask,
    Question,
    QuestionAttempt,
    ReviewAttempt,
    ReviewSession,
    Thread,
    WrongBookItem,
)
from app.services.plan.policy import evaluate_learning_activity, execute_policy_result
from app.services.plan.candidates import REVIEW_TASK_CANDIDATE_SOURCE, REVIEW_TASK_CANDIDATE_SOURCES
from app.services.review_selection import (
    STRATEGY_SRS_DUE_TODAY,
    ReviewSelection,
    count_due_review_items,
    list_due_review_item_ids,
    count_open_review_items,
    review_interval_days,
    select_review_items,
)
from app.services.thread_events import (
    append_card_update_event,
    emit_assistant_message,
    find_latest_card_by_type,
    patch_message_card,
)


def _normalize_selected(value: str) -> str:
    return str(value or "").strip().upper()


def _strategy_item_ids(session: ReviewSession) -> list[int]:
    strategy_json = session.strategy_json if isinstance(session.strategy_json, dict) else {}
    raw_item_ids = strategy_json.get("item_ids")
    if not isinstance(raw_item_ids, list):
        return []
    return [int(item_id) for item_id in raw_item_ids if str(item_id).strip()]


def _load_review_parent(db: Session, *, user_id: int, parent_thread_id) -> Thread:
    if parent_thread_id is None:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "parent_thread_required", "review thread 必须指定 parent_thread_id")
    parent_id = coerce_uuid(parent_thread_id, code="parent_thread_invalid", message="parent_thread_id 无效")
    parent = db.scalar(
        select(Thread)
        .where(and_(Thread.id == parent_id, Thread.user_id == user_id, Thread.kind == "home"))
        .with_for_update()
    )
    if parent is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "thread_not_found", "线程不存在")
    return parent


def _load_review_plan_task(db: Session, *, user_id: int, plan_task_id) -> PlanTask | None:
    if plan_task_id is None:
        return None
    task_id = coerce_uuid(plan_task_id, code="plan_task_invalid", message="plan_task_id 无效")
    task = db.scalar(select(PlanTask).where(PlanTask.id == task_id).with_for_update())
    if (
        task is None
        or int(task.user_id) != int(user_id)
        or task.task_type != "review"
        or task.status not in {"pending", "in_progress", "rolled_over"}
        or task.completed_at is not None
        or task.skipped_at is not None
    ):
        raise api_error(status.HTTP_409_CONFLICT, "plan_task_invalid", "计划任务当前不可复习")
    return task


def find_in_progress_review_thread(db: Session, *, user_id: int) -> Thread | None:
    session = db.scalar(
        select(ReviewSession)
        .where(and_(ReviewSession.user_id == user_id, ReviewSession.status == "in_progress"))
        .with_for_update()
    )
    if session is None:
        return None
    return db.scalar(select(Thread).where(and_(Thread.id == session.thread_id, Thread.user_id == user_id)))


def _string_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


def _select_plan_policy_review_items(
    db: Session,
    *,
    user_id: int,
    plan_task: PlanTask,
    total_questions: int,
) -> ReviewSelection | None:
    ref_json = plan_task.ref_json if isinstance(plan_task.ref_json, dict) else {}
    source = str(ref_json.get("source") or "")
    if source not in REVIEW_TASK_CANDIDATE_SOURCES:
        return None

    question_uids = _string_list(ref_json.get("wrong_question_uids") or ref_json.get("question_uids"))
    if not question_uids:
        raise api_error(status.HTTP_409_CONFLICT, "directed_review_missing_questions", "复习任务缺少定向错题")

    rows = db.scalars(
        select(WrongBookItem)
        .join(Question, Question.question_uid == WrongBookItem.question_uid)
        .where(
            and_(
                WrongBookItem.user_id == user_id,
                WrongBookItem.question_uid.in_(question_uids),
                WrongBookItem.mastered.is_(False),
                WrongBookItem.removed_at.is_(None),
                Question.answer_type == "single_choice",
            )
        )
        .with_for_update()
    ).all()
    by_uid = {item.question_uid: item for item in rows}
    items = [by_uid[uid] for uid in question_uids if uid in by_uid][: max(1, int(total_questions or 10))]
    if not items:
        raise api_error(status.HTTP_409_CONFLICT, "directed_review_items_unavailable", "建议复习的错题已不可用")

    return ReviewSelection(
        strategy=source or REVIEW_TASK_CANDIDATE_SOURCE,
        items=items,
        skipped_item_ids=[],
        open_count=count_open_review_items(db, user_id=user_id),
        due_count=count_due_review_items(db, user_id=user_id, now=now_utc()),
    )


def create_or_get_review_thread(
    db: Session,
    *,
    user_id: int,
    parent_thread_id,
    plan_task_id=None,
) -> Thread:
    parent = _load_review_parent(db, user_id=user_id, parent_thread_id=parent_thread_id)
    plan_task = _load_review_plan_task(db, user_id=user_id, plan_task_id=plan_task_id)
    existing = find_in_progress_review_thread(db, user_id=user_id)
    if existing is not None:
        return existing

    total_questions = int(settings.review_questions_per_session)
    selection = None
    if plan_task is not None:
        selection = _select_plan_policy_review_items(
            db,
            user_id=user_id,
            plan_task=plan_task,
            total_questions=total_questions,
        )
    if selection is None:
        selection = select_review_items(
            db,
            user_id=user_id,
            total_questions=total_questions,
            now=now_utc(),
        )
    if selection.open_count <= 0:
        raise api_error(status.HTTP_409_CONFLICT, "wrong_book_empty", "错题本为空")
    if not selection.items:
        raise api_error(status.HTTP_409_CONFLICT, "no_due_items", "暂无到期错题")

    thread = Thread(
        user_id=user_id,
        kind="review",
        parent_thread_id=parent.id,
        title=plan_task.title if plan_task is not None else "错题复习",
    )
    db.add(thread)
    db.flush()

    session = ReviewSession(
        user_id=user_id,
        thread_id=thread.id,
        plan_task_id=plan_task.id if plan_task is not None else None,
        mode=settings.review_default_mode,
        total_questions=len(selection.items),
        correct_count=0,
        total_time_ms=0,
        status="in_progress",
        strategy_json={
            "strategy": STRATEGY_SRS_DUE_TODAY,
            "item_ids": [int(item.id) for item in selection.items],
            "question_uids": [item.question_uid for item in selection.items],
            "mastery_skipped_item_ids": selection.skipped_item_ids,
        },
    )
    if plan_task is not None:
        plan_task.status = "in_progress"
    db.add(session)
    db.flush()
    return thread


def get_review_session_for_thread(db: Session, *, thread_id, user_id: int) -> ReviewSession:
    session = db.scalar(
        select(ReviewSession)
        .where(and_(ReviewSession.thread_id == thread_id, ReviewSession.user_id == user_id))
        .with_for_update()
    )
    if session is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "review_session_not_found", "复习会话不存在")
    return session


def _load_question(db: Session, *, question_uid: str) -> Question:
    question = db.scalar(select(Question).where(Question.question_uid == question_uid))
    if question is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "review_question_not_found", "复习题不存在")
    return question


def _load_previous_attempt_snapshot(db: Session, *, user_id: int, item: WrongBookItem) -> dict | None:
    attempt = db.scalar(
        select(QuestionAttempt)
        .where(and_(QuestionAttempt.user_id == user_id, QuestionAttempt.question_uid == item.question_uid))
        .order_by(QuestionAttempt.submitted_at.desc())
    )
    if attempt is None:
        return None
    user_answer = attempt.user_answer if isinstance(attempt.user_answer, dict) else {}
    submitted_at = attempt.submitted_at
    if submitted_at is not None and submitted_at.tzinfo is None:
        submitted_at = submitted_at.replace(tzinfo=UTC)
    return {
        "selected": user_answer.get("selected"),
        "submitted_at": submitted_at.isoformat() if submitted_at is not None else None,
        "review_count": int(item.review_count or 0),
    }


def build_next_review_question_card(db: Session, *, session: ReviewSession) -> dict | None:
    if session.status != "in_progress":
        return None

    answered_count = int(
        db.scalar(select(func.count()).select_from(ReviewAttempt).where(ReviewAttempt.session_id == session.id)) or 0
    )
    if answered_count >= int(session.total_questions):
        return None

    item_ids = _strategy_item_ids(session)
    if answered_count >= len(item_ids):
        raise api_error(status.HTTP_404_NOT_FOUND, "review_question_not_found", "复习题不存在")

    item = db.scalar(
        select(WrongBookItem)
        .where(and_(WrongBookItem.id == item_ids[answered_count], WrongBookItem.user_id == int(session.user_id)))
        .with_for_update()
    )
    if item is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "review_question_not_found", "复习题不存在")

    question = _load_question(db, question_uid=item.question_uid)
    previous_attempt = _load_previous_attempt_snapshot(db, user_id=int(session.user_id), item=item)
    return build_review_question_card(
        session=session,
        wrong_book_item=item,
        question=question,
        sequence_number=answered_count + 1,
        previous_attempt=previous_attempt,
    )


def _insert_attempt(
    db: Session,
    *,
    session: ReviewSession,
    user_id: int,
    item: WrongBookItem,
    question: Question,
    sequence_number: int,
    card_id: str,
    selected: str,
    correct: bool,
    mastered_after: bool,
    previous_answer_snapshot: dict | None,
    time_spent_ms: int,
    now: datetime,
) -> None:
    attempt = ReviewAttempt(
        session_id=session.id,
        user_id=user_id,
        wrong_book_item_id=int(item.id),
        question_uid=question.question_uid,
        sequence_number=sequence_number,
        card_id=UUID(str(card_id)),
        user_answer={"selected": selected},
        previous_answer_snapshot=previous_answer_snapshot,
        correct=correct,
        mastered_after=mastered_after,
        time_spent_ms=int(time_spent_ms or 0),
        submitted_at=now,
    )
    try:
        with db.begin_nested():
            db.add(attempt)
            db.flush()
    except IntegrityError as exc:
        raise api_error(status.HTTP_409_CONFLICT, "card_state_invalid", "当前卡片状态不允许提交") from exc


def _advance_wrong_book_item(*, item: WrongBookItem, correct: bool, now: datetime) -> bool:
    item.updated_at = now

    if correct:
        item.consecutive_correct = int(item.consecutive_correct or 0) + 1
        if int(item.consecutive_correct or 0) >= int(settings.review_mastered_threshold):
            item.mastered = True
            item.next_review_at = None
            return True
        interval_days = review_interval_days(int(item.review_count or 0))
        item.next_review_at = now + timedelta(days=interval_days)
        return False

    item.consecutive_correct = 0
    item.mastered = False
    item.review_count = int(item.review_count or 0) + 1
    item.next_review_at = now + timedelta(days=1)
    return False


def _format_next_review_summary(db: Session, *, attempts: list[ReviewAttempt]) -> str:
    if not attempts:
        return "本次没有产生新的复习安排。"
    item_ids = [int(attempt.wrong_book_item_id) for attempt in attempts]
    rows = db.scalars(select(WrongBookItem).where(WrongBookItem.id.in_(item_ids))).all()
    scheduled = []
    for item in rows:
        if item.mastered or item.next_review_at is None:
            continue
        next_at = item.next_review_at
        if next_at.tzinfo is None:
            next_at = next_at.replace(tzinfo=UTC)
        scheduled.append(next_at.date().isoformat())
    if not scheduled:
        return "本次复习题已全部掌握。"
    return f"已处理 {len(attempts)} 条，下次复习最早 {min(scheduled)}"


def maybe_sync_wrong_book_card_on_home(
    db: Session,
    *,
    user_id: int,
    apply_existing_patch: bool = False,
    recent_added_count: int = 0,
) -> dict | None:
    home = db.scalar(select(Thread).where(and_(Thread.user_id == user_id, Thread.kind == "home")).with_for_update())
    if home is None:
        return None

    due = count_due_review_items(db, user_id=user_id, now=now_utc())
    open_total = count_open_review_items(db, user_id=user_id)
    due_item_ids = list_due_review_item_ids(db, user_id=user_id, now=now_utc()) if due > 0 else []
    existing = find_latest_card_by_type(db, user_id=user_id, card_type=WRONG_BOOK_CARD_TYPE)

    if existing is not None:
        if existing.card.get("state") == "dismissed" and open_total > 0:
            emit_assistant_message(
                db,
                thread=home,
                content=[
                    build_wrong_book_card(
                        due_today_count=due,
                        total_open_count=open_total,
                        recent_added_count=recent_added_count,
                        due_item_ids=due_item_ids,
                    )
                ],
            )
            return None

        patch = build_wrong_book_card_patch(
            due_today_count=due,
            total_open_count=open_total,
            recent_added_count=recent_added_count,
            current_card=existing.card,
            due_item_ids=due_item_ids,
        )
        if apply_existing_patch:
            card_id = UUID(str(existing.card["card_id"]))
            patch_message_card(existing.message, card_id=card_id, patch=patch)
            append_card_update_event(db, message=existing.message, card_id=card_id, patch=patch)
            return None
        return patch

    if open_total <= 0:
        return None

    emit_assistant_message(
        db,
        thread=home,
        content=[
            build_wrong_book_card(
                due_today_count=due,
                total_open_count=open_total,
                recent_added_count=recent_added_count,
                due_item_ids=due_item_ids,
            )
        ],
    )
    return None


def _finish_review_session(
    db: Session,
    *,
    user_id: int,
    session: ReviewSession,
    now: datetime,
) -> tuple[dict, list[list[dict]], list[tuple[str, dict]]]:
    session.status = "finished"
    session.finished_at = now

    attempts = db.scalars(
        select(ReviewAttempt)
        .where(ReviewAttempt.session_id == session.id)
        .order_by(ReviewAttempt.sequence_number.asc())
    ).all()
    wrong_uids = [attempt.question_uid for attempt in attempts if not attempt.correct]
    mastered_added = sum(1 for attempt in attempts if attempt.mastered_after)

    plan_task_title = None
    activity: LearningActivity | None = None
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
                type="review_session",
                ref_type="plan_task",
                ref_id=str(plan_task.id),
                duration_ms=int(session.total_time_ms or 0),
                alignment="aligned",
                occurred_at=now,
            )
            db.add(activity)
            db.flush()
    else:
        activity = LearningActivity(
            user_id=user_id,
            type="review_session",
            ref_type="review_session",
            ref_id=str(session.id),
            duration_ms=int(session.total_time_ms or 0),
            alignment="ad_hoc_far",
            occurred_at=now,
        )
        db.add(activity)
        db.flush()
    policy_result = evaluate_learning_activity(db, user_id=user_id, activity=activity)
    policy_execution = execute_policy_result(db, user_id=user_id, result=policy_result)

    wrong_book_patch = maybe_sync_wrong_book_card_on_home(db, user_id=user_id)
    from app.services.plan.adjustment_center import sync_plan_adjustment_card_on_home

    adjustment_patch = sync_plan_adjustment_card_on_home(db, user_id=user_id)
    summary_card = build_review_summary_card(
        session_id=str(session.id),
        plan_task_id=str(session.plan_task_id) if session.plan_task_id else None,
        plan_task_title=plan_task_title,
        correct=int(session.correct_count or 0),
        total=int(session.total_questions),
        time_spent_ms=int(session.total_time_ms or 0),
        mastered_added=mastered_added,
        wrong_question_uids=[str(uid) for uid in wrong_uids],
        new_next_review_summary=_format_next_review_summary(db, attempts=attempts),
    )
    patches: list[tuple[str, dict]] = list(policy_execution.follow_up_card_type_patches)
    if wrong_book_patch:
        patches.append((WRONG_BOOK_CARD_TYPE, wrong_book_patch))
    if adjustment_patch:
        patches.append(("plan_adjustment_card", adjustment_patch))
    return summary_card, policy_execution.follow_up_messages, patches


@dataclass(frozen=True)
class ReviewSubmitResult:
    response_result: dict
    card_patch: dict
    follow_up_messages: list[list[dict]]
    follow_up_card_type_patches: list[tuple[str, dict]]


def handle_review_question_submit(
    db: Session,
    *,
    user_id: int,
    card_id: str,
    card: dict,
    payload: ReviewQuestionSubmitPayload,
) -> ReviewSubmitResult:
    now = now_utc()
    card_payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    session_id = str(card_payload.get("session_id") or "").strip()
    question_uid = str(card_payload.get("question_uid") or "").strip()
    sequence_number = int(card_payload.get("sequence_number") or 0)
    wrong_book_item_id = int(card_payload.get("wrong_book_item_id") or 0)
    if not session_id or not question_uid or sequence_number <= 0 or wrong_book_item_id <= 0:
        raise api_error(status.HTTP_404_NOT_FOUND, "review_question_not_found", "复习题不存在")

    session = db.scalar(
        select(ReviewSession)
        .where(and_(ReviewSession.id == UUID(session_id), ReviewSession.user_id == user_id))
        .with_for_update()
    )
    if session is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "review_session_not_found", "复习会话不存在")
    if session.status != "in_progress":
        raise api_error(status.HTTP_409_CONFLICT, "card_state_invalid", "当前卡片状态不允许提交")

    item_ids = _strategy_item_ids(session)
    if sequence_number > len(item_ids) or item_ids[sequence_number - 1] != wrong_book_item_id:
        raise api_error(status.HTTP_404_NOT_FOUND, "review_question_not_found", "复习题不存在")

    item = db.scalar(
        select(WrongBookItem)
        .where(and_(WrongBookItem.id == wrong_book_item_id, WrongBookItem.user_id == user_id))
        .with_for_update()
    )
    if item is None or item.question_uid != question_uid:
        raise api_error(status.HTTP_404_NOT_FOUND, "review_question_not_found", "复习题不存在")
    question = _load_question(db, question_uid=question_uid)

    selected = _normalize_selected(payload.selected)
    correct_answer = _normalize_selected(question.answer)
    correct = selected == correct_answer
    mastered_after = _advance_wrong_book_item(item=item, correct=correct, now=now)

    _insert_attempt(
        db,
        session=session,
        user_id=user_id,
        item=item,
        question=question,
        sequence_number=sequence_number,
        card_id=card_id,
        selected=selected,
        correct=correct,
        mastered_after=mastered_after,
        previous_answer_snapshot=card_payload.get("previous_attempt") if isinstance(card_payload, dict) else None,
        time_spent_ms=payload.time_spent_ms,
        now=now,
    )
    session.correct_count = int(session.correct_count or 0) + (1 if correct else 0)
    session.total_time_ms = int(session.total_time_ms or 0) + int(payload.time_spent_ms or 0)

    card_patch = QuestionGenerator().generate_submit_patch(
        QuestionSubmitPatchInput(
            selected=selected,
            correct=correct,
            correct_answer=correct_answer,
            analysis=question.analysis,
            time_spent_ms=int(payload.time_spent_ms or 0),
            submitted_at=now,
            mastered=mastered_after,
        ),
        current_card=card,
    )

    next_card = build_next_review_question_card(db, session=session)
    follow_up_messages: list[list[dict]] = []
    follow_up_patches: list[tuple[str, dict]] = []
    finished = False
    if next_card is not None:
        follow_up_messages.append([next_card])
    else:
        summary_card, policy_follow_up_messages, follow_up_patches = _finish_review_session(
            db,
            user_id=user_id,
            session=session,
            now=now,
        )
        follow_up_messages.append([summary_card])
        follow_up_messages.extend(policy_follow_up_messages)
        finished = True

    return ReviewSubmitResult(
        response_result={
            "session_id": str(session.id),
            "question_uid": question.question_uid,
            "wrong_book_item_id": int(item.id),
            "selected": selected,
            "correct": correct,
            "finished": finished,
            "mastered": mastered_after,
        },
        card_patch=card_patch,
        follow_up_messages=follow_up_messages,
        follow_up_card_type_patches=follow_up_patches,
    )


def start_review_from_home_card(db: Session, *, user_id: int) -> tuple[Thread, ReviewSession]:
    home = db.scalar(select(Thread).where(and_(Thread.user_id == user_id, Thread.kind == "home")).with_for_update())
    if home is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "thread_not_found", "首页线程不存在")
    thread = create_or_get_review_thread(db, user_id=user_id, parent_thread_id=home.id, plan_task_id=None)
    session = get_review_session_for_thread(db, thread_id=thread.id, user_id=user_id)
    return thread, session
