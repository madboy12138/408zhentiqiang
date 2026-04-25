from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import func, select

from app.cards.plan_card import PLAN_CARD_TYPE
from app.cards.wrong_book_card import build_wrong_book_card
from app.models import (
    LearningActivity,
    Message,
    PlanTask,
    Question,
    ReviewAttempt,
    ReviewSession,
    StudyPlan,
    Thread,
    UserKnowledgeState,
    WrongBookItem,
)
from app.services.plan import build_plan_card_from_plan
from app.services.review_selection import STRATEGY_SRS_DUE_TODAY, select_review_items
from app.services.thread_events import emit_assistant_message
from tests.helpers import auth_headers, create_home_thread, post_card_action, read_thread_stream


def _now() -> datetime:
    return datetime.now(UTC)


def _options() -> list[dict]:
    return [
        {"key": "A", "text": "选项 A"},
        {"key": "B", "text": "选项 B"},
        {"key": "C", "text": "选项 C"},
        {"key": "D", "text": "选项 D"},
    ]


def _seed_questions(db, *, count: int = 3, start_id: int = 800, point_prefix: str = "408-DS-R") -> list[Question]:
    questions = []
    for index in range(count):
        sequence = index + 1
        question = Question(
            id=start_id + index,
            question_uid=f"review-ds-{start_id + index}",
            exam_code="408",
            year=2026,
            question_id=start_id + index,
            answer_type="single_choice",
            question_type="choice",
            scorer_key="",
            rubric_template_key="",
            rubric_template_version="",
            result_view_key="",
            section="ds",
            score=2,
            title=f"DS 复习题 {sequence}",
            stem=f"DS 复习题干 {sequence}",
            analysis=f"复习解析 {sequence}",
            point_ids=[f"{point_prefix}{sequence}"],
            options=_options(),
            answer="A" if sequence == 1 else "B",
            sub_questions=[],
            grading_rubric={},
            grading_rubric_draft={},
        )
        db.add(question)
        questions.append(question)
    db.flush()
    return questions


def _seed_wrong_book_items(db, *, user_id: int = 42, questions: list[Question], due_at: datetime | None = None) -> list[WrongBookItem]:
    due = due_at or (_now() - timedelta(days=1))
    items = []
    for question in questions:
        item = WrongBookItem(
            user_id=user_id,
            exam_code=question.exam_code,
            question_uid=question.question_uid,
            year=int(question.year),
            question_id=int(question.question_id),
            count=1,
            last_triggered_at=due - timedelta(days=1),
            next_review_at=due,
            created_at=due - timedelta(days=1),
            updated_at=due - timedelta(days=1),
        )
        db.add(item)
        items.append(item)
    db.flush()
    return items


def _create_review_plan_task(db, *, user_id: int = 42) -> tuple[StudyPlan, PlanTask]:
    today = date.today()
    plan = StudyPlan(
        user_id=user_id,
        valid_from=today,
        valid_to=today + timedelta(days=6),
        is_active=True,
        generation_context_json={"rationale": "测试复习计划"},
    )
    db.add(plan)
    db.flush()
    task = PlanTask(
        plan_id=plan.id,
        user_id=user_id,
        date=today,
        section="DS",
        task_type="review",
        task_source="auto",
        point_ids=["408-DS-R1"],
        estimated_minutes=20,
        title="线性表错题复习",
        narrative="完成错题复习。",
        sort_order=1,
    )
    db.add(task)
    db.flush()
    return plan, task


def _latest_card(SessionLocal, *, card_type: str, state: str | None = None) -> dict:
    with SessionLocal() as db:
        messages = db.scalars(select(Message).where(Message.user_id == 42).order_by(Message.created_at.desc())).all()
        for message in messages:
            for part in reversed(message.content or []):
                if not isinstance(part, dict) or part.get("type") != "card":
                    continue
                if part.get("card_type") != card_type:
                    continue
                if state is not None and part.get("state") != state:
                    continue
                return part
    raise AssertionError(f"{card_type} card not found")


def _emit_wrong_book_card(SessionLocal, *, home_thread_id: str) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(str(home_thread_id))))
        due = db.scalar(select(func.count()).select_from(WrongBookItem).where(WrongBookItem.user_id == 42))
        emit_assistant_message(
            db,
            thread=thread,
            content=[build_wrong_book_card(due_today_count=int(due or 0), total_open_count=int(due or 0))],
        )
        db.commit()


def _emit_plan_card(SessionLocal, *, home_thread_id: str, plan: StudyPlan, task: PlanTask) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(str(home_thread_id))))
        plan_row = db.scalar(select(StudyPlan).where(StudyPlan.id == plan.id))
        task_row = db.scalar(select(PlanTask).where(PlanTask.id == task.id))
        emit_assistant_message(db, thread=thread, content=[build_plan_card_from_plan(plan_row, [task_row])])
        db.commit()


def _create_review_thread(app_client, *, home_thread_id: str, plan_task_id: str | None = None):
    ref = {"plan_task_id": plan_task_id} if plan_task_id else {}
    return app_client.post(
        "/api/v1/threads",
        json={
            "kind": "review",
            "client": "web",
            "parent_thread_id": home_thread_id,
            "ref": ref,
        },
        headers=auth_headers(),
    )


def test_review_selection_uses_due_srs_and_single_round_mastery_skip(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        questions = _seed_questions(db, count=3, start_id=900)
        items = _seed_wrong_book_items(db, questions=questions)
        items[0].manual_flag = True
        db.add(
            UserKnowledgeState(
                user_id=42,
                point_id=questions[0].point_ids[0],
                mastery_score=Decimal("0.950"),
                confidence=Decimal("0.900"),
                last_activity_at=_now(),
                updated_at=_now(),
            )
        )
        db.flush()

        selection = select_review_items(db, user_id=42, total_questions=2, now=_now())

        assert selection.strategy == STRATEGY_SRS_DUE_TODAY
        assert [item.id for item in selection.items] == [items[1].id]
        assert selection.skipped_item_ids == [items[0].id]
        assert items[0].next_review_at > _now()


def test_wrong_book_card_starts_review_and_submit_finishes_session(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        questions = _seed_questions(db, count=2, start_id=810)
        items = _seed_wrong_book_items(db, questions=questions)
        items[0].consecutive_correct = 1
        items[0].review_count = 1
        items[1].review_count = 2
        db.commit()

    _emit_wrong_book_card(SessionLocal, home_thread_id=home_thread["id"])
    wrong_book_card = _latest_card(SessionLocal, card_type="wrong_book_card", state="active")
    start_response = post_card_action(app_client, card_id=wrong_book_card["card_id"], action_id="start_review")

    assert start_response.status_code == 200
    review_thread_id = start_response.json()["result"]["thread_id"]
    read_thread_stream(app_client, thread_id=review_thread_id)
    first_card = _latest_card(SessionLocal, card_type="question_card", state="active")

    idempotency_key = uuid4()
    first_submit = post_card_action(
        app_client,
        card_id=first_card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
        idempotency_key=idempotency_key,
    )
    cached_submit = post_card_action(
        app_client,
        card_id=first_card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
        idempotency_key=idempotency_key,
    )
    duplicate_submit = post_card_action(
        app_client,
        card_id=first_card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
    )

    assert first_submit.status_code == 200
    assert cached_submit.status_code == 200
    assert duplicate_submit.status_code == 409
    assert duplicate_submit.json()["detail"]["code"] == "card_state_invalid"

    second_card = _latest_card(SessionLocal, card_type="question_card", state="active")
    second_submit = post_card_action(
        app_client,
        card_id=second_card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 200},
    )
    assert second_submit.status_code == 200

    summary_card = _latest_card(SessionLocal, card_type="session_summary")
    wrong_book_card_after = _latest_card(SessionLocal, card_type="wrong_book_card")

    assert summary_card["payload"]["correct"] == 1
    assert summary_card["payload"]["total"] == 2
    assert summary_card["payload"]["mastered_added"] == 1
    assert wrong_book_card_after["payload"]["due_today_count"] == 0
    assert wrong_book_card_after["payload"]["total_open_count"] == 1
    assert wrong_book_card_after["payload"]["recent_added_count"] == 0

    with SessionLocal() as db:
        session = db.scalar(select(ReviewSession).where(ReviewSession.thread_id == UUID(review_thread_id)))
        attempts = db.scalars(select(ReviewAttempt).where(ReviewAttempt.session_id == session.id)).all()
        first_item = db.scalar(select(WrongBookItem).where(WrongBookItem.question_uid == "review-ds-810"))
        second_item = db.scalar(select(WrongBookItem).where(WrongBookItem.question_uid == "review-ds-811"))
        activity = db.scalar(select(LearningActivity).where(LearningActivity.type == "review_session"))

    attempts_by_item = {int(attempt.wrong_book_item_id): attempt for attempt in attempts}
    second_next_review_at = second_item.next_review_at
    if second_next_review_at.tzinfo is None:
        second_next_review_at = second_next_review_at.replace(tzinfo=UTC)
    second_submitted_at = attempts_by_item[int(second_item.id)].submitted_at
    if second_submitted_at.tzinfo is None:
        second_submitted_at = second_submitted_at.replace(tzinfo=UTC)

    assert session.status == "finished"
    assert session.correct_count == 1
    assert session.total_time_ms == 300
    assert len(attempts) == 2
    assert first_item.mastered is True
    assert first_item.next_review_at is None
    assert first_item.review_count == 1
    assert second_item.consecutive_correct == 0
    assert second_item.review_count == 3
    assert second_item.next_review_at is not None
    assert second_next_review_at == second_submitted_at + timedelta(days=1)
    assert (
        summary_card["payload"]["new_next_review_summary"]
        == f"已处理 2 条，下次复习最早 {second_next_review_at.date().isoformat()}"
    )
    assert activity.ref_type == "review_session"
    assert activity.duration_ms == 300


def test_review_submit_correct_keeps_review_count_and_uses_current_interval(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        questions = _seed_questions(db, count=1, start_id=820)
        items = _seed_wrong_book_items(db, questions=questions)
        items[0].review_count = 2
        items[0].consecutive_correct = 0
        item_id = int(items[0].id)
        db.commit()

    _emit_wrong_book_card(SessionLocal, home_thread_id=home_thread["id"])
    wrong_book_card = _latest_card(SessionLocal, card_type="wrong_book_card", state="active")
    start_response = post_card_action(app_client, card_id=wrong_book_card["card_id"], action_id="start_review")
    assert start_response.status_code == 200
    review_thread_id = start_response.json()["result"]["thread_id"]
    read_thread_stream(app_client, thread_id=review_thread_id)
    card = _latest_card(SessionLocal, card_type="question_card", state="active")
    submit_response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
    )
    assert submit_response.status_code == 200
    summary_card = _latest_card(SessionLocal, card_type="session_summary")

    with SessionLocal() as db:
        session = db.scalar(select(ReviewSession).where(ReviewSession.thread_id == UUID(review_thread_id)))
        attempt = db.scalar(select(ReviewAttempt).where(ReviewAttempt.session_id == session.id))
        item = db.scalar(select(WrongBookItem).where(WrongBookItem.id == item_id))

    next_review_at = item.next_review_at
    if next_review_at.tzinfo is None:
        next_review_at = next_review_at.replace(tzinfo=UTC)
    submitted_at = attempt.submitted_at
    if submitted_at.tzinfo is None:
        submitted_at = submitted_at.replace(tzinfo=UTC)

    assert item.consecutive_correct == 1
    assert item.review_count == 2
    assert item.mastered is False
    assert next_review_at == submitted_at + timedelta(days=4)
    assert (
        summary_card["payload"]["new_next_review_summary"]
        == f"已处理 1 条，下次复习最早 {next_review_at.date().isoformat()}"
    )


def test_review_thread_from_plan_task_finishes_and_patches_plan_card(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        questions = _seed_questions(db, count=1, start_id=830)
        _seed_wrong_book_items(db, questions=questions)
        plan, task = _create_review_plan_task(db)
        db.commit()
        task_id = str(task.id)
    _emit_plan_card(SessionLocal, home_thread_id=home_thread["id"], plan=plan, task=task)

    response = _create_review_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)
    assert response.status_code == 200
    review_thread_id = response.json()["id"]
    read_thread_stream(app_client, thread_id=review_thread_id)
    card = _latest_card(SessionLocal, card_type="question_card", state="active")
    submit_response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
    )

    assert submit_response.status_code == 200
    plan_card = _latest_card(SessionLocal, card_type=PLAN_CARD_TYPE)
    assert plan_card["payload"]["tasks"][0]["completed"] is True
    assert plan_card["payload"]["tasks"][0]["status"] == "done"

    with SessionLocal() as db:
        activity = db.scalar(select(LearningActivity).where(LearningActivity.type == "review_session"))
        task_row = db.scalar(select(PlanTask).where(PlanTask.id == task.id))

    assert activity.ref_type == "plan_task"
    assert activity.ref_id == task_id
    assert task_row.status == "done"
    assert task_row.completed_at is not None


def test_review_submit_forced_error_rolls_back_attempt_and_srs_state(app_client, sqlite_engine, monkeypatch) -> None:
    from app.core.config import settings

    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        questions = _seed_questions(db, count=1, start_id=840)
        items = _seed_wrong_book_items(db, questions=questions)
        item_id = items[0].id
        original_next_review_at = items[0].next_review_at
        db.commit()

    _emit_wrong_book_card(SessionLocal, home_thread_id=home_thread["id"])
    wrong_book_card = _latest_card(SessionLocal, card_type="wrong_book_card", state="active")
    start_response = post_card_action(app_client, card_id=wrong_book_card["card_id"], action_id="start_review")
    assert start_response.status_code == 200
    review_thread_id = start_response.json()["result"]["thread_id"]
    read_thread_stream(app_client, thread_id=review_thread_id)
    card = _latest_card(SessionLocal, card_type="question_card", state="active")

    monkeypatch.setattr(settings, "agent_force_action_error", "review_question.submit")
    response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
    )

    assert response.status_code == 500
    with SessionLocal() as db:
        attempt_count = db.scalar(select(func.count()).select_from(ReviewAttempt))
        item = db.scalar(select(WrongBookItem).where(WrongBookItem.id == item_id))
        messages = db.scalars(select(Message).where(Message.user_id == 42)).all()
        card_states = [
            part.get("state")
            for message in messages
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("card_id") == card["card_id"]
        ]

    assert attempt_count == 0
    assert item.review_count == 0
    assert item.next_review_at.replace(tzinfo=UTC) == original_next_review_at
    assert card_states == ["active"]
