from __future__ import annotations

import random
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from app.cards.plan_adjustment import PLAN_ADJUSTMENT_CARD_TYPE
from app.cards.plan_card import PLAN_CARD_TYPE
from app.models import (
    LearningActivity,
    Message,
    PlanAdjustmentCandidate,
    PlanTask,
    PracticeSession,
    Question,
    QuestionAttempt,
    ReviewSession,
    StudyPlan,
    Thread,
    UserKnowledgeState,
    WrongBookItem,
)
from app.services.plan import build_plan_card_from_plan
from app.services.plan.candidates import serialize_plan_candidate, upsert_review_task_candidate
from app.services.practice_selection import (
    STRATEGY_BY_POINTS,
    STRATEGY_BY_SECTION,
    STRATEGY_RELAXED,
    select_practice_questions,
)
from app.services.thread_events import emit_assistant_message
from tests.helpers import auth_headers, create_home_thread, post_card_action, read_thread_stream


def _options() -> list[dict]:
    return [
        {"key": "A", "text": "选项 A"},
        {"key": "B", "text": "选项 B"},
        {"key": "C", "text": "选项 C"},
        {"key": "D", "text": "选项 D"},
    ]


def _seed_questions(db, *, section: str = "ds", count: int = 10, point_ids=None, start_id: int = 100) -> list[Question]:
    point_ids = list(point_ids or [])
    questions = []
    for index in range(count):
        sequence = index + 1
        question = Question(
            id=start_id + index,
            question_uid=f"practice-{section}-{start_id + index}",
            exam_code="408",
            year=2026,
            question_id=start_id + index,
            answer_type="single_choice",
            question_type="choice",
            scorer_key="",
            rubric_template_key="",
            rubric_template_version="",
            result_view_key="",
            section=section,
            score=2,
            title=f"{section.upper()} 练习题 {sequence}",
            stem=f"{section.upper()} 练习题干 {sequence}",
            analysis=f"解析 {sequence}",
            point_ids=point_ids,
            options=_options(),
            answer="A" if sequence <= 5 else "B",
            sub_questions=[],
            grading_rubric={},
            grading_rubric_draft={},
        )
        db.add(question)
        questions.append(question)
    db.flush()
    return questions


def _create_plan_task(db, *, user_id: int = 42, task_type: str = "practice", point_ids=None) -> tuple[StudyPlan, PlanTask]:
    today = date.today()
    plan = StudyPlan(
        user_id=user_id,
        valid_from=today,
        valid_to=today + timedelta(days=6),
        is_active=False,
        generation_context_json={"rationale": "测试计划"},
    )
    db.add(plan)
    db.flush()
    task = PlanTask(
        plan_id=plan.id,
        user_id=user_id,
        date=today,
        section="DS",
        task_type=task_type,
        task_source="auto",
        point_ids=list(point_ids or []),
        estimated_minutes=30,
        title="线性表 10 题练习",
        narrative="完成 10 题。",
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


def _emit_home_plan_card(SessionLocal, *, home_thread_id: str, plan: StudyPlan, task: PlanTask) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(str(home_thread_id))))
        plan = db.scalar(select(StudyPlan).where(StudyPlan.id == plan.id))
        task = db.scalar(select(PlanTask).where(PlanTask.id == task.id))
        emit_assistant_message(db, thread=thread, content=[build_plan_card_from_plan(plan, [task])])
        db.commit()


def _create_practice_thread(app_client, *, home_thread_id: str, plan_task_id: str):
    return app_client.post(
        "/api/v1/threads",
        json={
            "kind": "practice",
            "client": "web",
            "parent_thread_id": home_thread_id,
            "ref": {"plan_task_id": plan_task_id},
        },
        headers=auth_headers(),
    )


def test_practice_thread_create_reuses_in_progress_session(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_questions(db, point_ids=["408-DS-P1"])
        _plan, task = _create_plan_task(db, point_ids=["408-DS-P1"])
        db.commit()
        task_id = str(task.id)

    first = _create_practice_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)
    second = _create_practice_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["kind"] == "practice"
    assert first.json()["parent_thread_id"] == home_thread["id"]

    with SessionLocal() as db:
        sessions = db.scalars(select(PracticeSession).where(PracticeSession.plan_task_id == task.id)).all()
    assert len(sessions) == 1
    assert sessions[0].strategy_json["strategy"] == STRATEGY_BY_POINTS
    assert len(sessions[0].strategy_json["question_uids"]) == 10


def test_practice_thread_rejects_finished_and_non_practice_tasks(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_questions(db)
        _plan, completed_task = _create_plan_task(db)
        completed_task.completed_at = datetime.now(UTC)
        _other_plan, lecture_task = _create_plan_task(db, task_type="lecture")
        db.commit()
        completed_task_id = str(completed_task.id)
        lecture_task_id = str(lecture_task.id)

    completed_response = _create_practice_thread(
        app_client,
        home_thread_id=home_thread["id"],
        plan_task_id=completed_task_id,
    )
    lecture_response = _create_practice_thread(
        app_client,
        home_thread_id=home_thread["id"],
        plan_task_id=lecture_task_id,
    )

    assert completed_response.status_code == 409
    assert completed_response.json()["detail"]["code"] == "plan_task_invalid"
    assert lecture_response.status_code == 409
    assert lecture_response.json()["detail"]["code"] == "plan_task_invalid"


def test_practice_selection_uses_points_section_and_relaxed_recent_exclude(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    shuffle_calls: list[list[str]] = []

    def reverse_shuffle(items) -> None:
        shuffle_calls.append([question.question_uid for question in items])
        items.reverse()

    monkeypatch.setattr(random, "shuffle", reverse_shuffle)
    with SessionLocal() as db:
        point_questions = _seed_questions(db, point_ids=["408-DS-P1"], start_id=200)
        _plan, point_task = _create_plan_task(db, point_ids=["408-DS-P1"])
        point_selection = select_practice_questions(
            db,
            user_id=42,
            plan_task=point_task,
            total_questions=10,
            recent_exclude_days=7,
        )
        assert point_selection.strategy == STRATEGY_BY_POINTS
        assert [question.question_uid for question in point_selection.questions] == [
            question.question_uid for question in reversed(point_questions)
        ]
        assert shuffle_calls

        _seed_questions(db, point_ids=[], start_id=300)
        _section_plan, section_task = _create_plan_task(db, point_ids=["missing-point"])
        section_selection = select_practice_questions(
            db,
            user_id=42,
            plan_task=section_task,
            total_questions=10,
            recent_exclude_days=7,
        )
        assert section_selection.strategy == STRATEGY_BY_SECTION
        assert len(section_selection.questions) == 10
        assert {question.section for question in section_selection.questions} == {"ds"}

        recent_pool = db.scalars(
            select(Question).where(Question.answer_type == "single_choice", Question.section == "ds")
        ).all()
        thread = Thread(user_id=42, kind="practice", title="recent")
        db.add(thread)
        db.flush()
        session = PracticeSession(
            user_id=42,
            thread_id=thread.id,
            plan_task_id=section_task.id,
            section="ds",
            total_questions=max(len(recent_pool), 10),
            strategy_json={"strategy": STRATEGY_BY_SECTION, "question_uids": [q.question_uid for q in recent_pool]},
        )
        db.add(session)
        db.flush()
        for index, question in enumerate(recent_pool, start=1):
            db.add(
                QuestionAttempt(
                    session_id=session.id,
                    user_id=42,
                    question_uid=question.question_uid,
                    sequence_number=index,
                    card_id=uuid4(),
                    user_answer={"selected": "A"},
                    correct=True,
                    time_spent_ms=1,
                    submitted_at=datetime.now(UTC),
                )
            )
        db.flush()
        relaxed_selection = select_practice_questions(
            db,
            user_id=42,
            plan_task=section_task,
            total_questions=10,
            recent_exclude_days=7,
        )
        assert relaxed_selection.strategy == STRATEGY_RELAXED
        assert len(relaxed_selection.questions) == 10


def test_practice_submit_finishes_session_and_patches_home_plan_card(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_questions(db, point_ids=["408-DS-P1"], start_id=400)
        plan, task = _create_plan_task(db, point_ids=["408-DS-P1"])
        db.commit()
        task_id = str(task.id)
    _emit_home_plan_card(SessionLocal, home_thread_id=home_thread["id"], plan=plan, task=task)

    practice_response = _create_practice_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)
    assert practice_response.status_code == 200
    practice_thread_id = practice_response.json()["id"]
    read_thread_stream(app_client, thread_id=practice_thread_id)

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
    submitted_card = _latest_card(SessionLocal, card_type="question_card", state="submitted")
    assert submitted_card["payload"]["submitted"] is True
    assert submitted_card["payload"]["time_spent_ms"] == 100

    for _ in range(9):
        card = _latest_card(SessionLocal, card_type="question_card", state="active")
        response = post_card_action(
            app_client,
            card_id=card["card_id"],
            action_id="submit",
            payload={"selected": "A", "time_spent_ms": 100},
        )
        assert response.status_code == 200

    summary_card = _latest_card(SessionLocal, card_type="session_summary")
    plan_card = _latest_card(SessionLocal, card_type=PLAN_CARD_TYPE)

    assert summary_card["state"] == "active"
    assert summary_card["payload"]["correct"] == 5
    assert summary_card["payload"]["total"] == 10
    assert summary_card["payload"]["wrong_book_added"] == 5
    assert plan_card["payload"]["tasks"][0]["completed"] is True
    wrong_book_card = _latest_card(SessionLocal, card_type="wrong_book_card")
    assert wrong_book_card["payload"]["due_today_count"] == 0
    assert wrong_book_card["payload"]["total_open_count"] == 5
    assert wrong_book_card["payload"]["recent_added_count"] == 5

    with SessionLocal() as db:
        session = db.scalar(select(PracticeSession).where(PracticeSession.plan_task_id == task.id))
        attempt_count = db.scalar(select(func.count()).select_from(QuestionAttempt).where(QuestionAttempt.session_id == session.id))
        wrong_count = db.scalar(select(func.count()).select_from(WrongBookItem).where(WrongBookItem.user_id == 42))
        mastery_count = db.scalar(select(func.count()).select_from(UserKnowledgeState).where(UserKnowledgeState.user_id == 42))
        activity = db.scalar(select(LearningActivity).where(LearningActivity.type == "practice_session"))
        task_row = db.scalar(select(PlanTask).where(PlanTask.id == task.id))

    assert session.status == "finished"
    assert session.correct_count == 5
    assert session.total_time_ms == 1000
    assert attempt_count == 10
    assert wrong_count == 5
    assert mastery_count >= 1
    assert activity.ref_type == "plan_task"
    assert activity.duration_ms == 1000
    assert task_row.status == "done"
    assert task_row.completed_at is not None


def test_low_practice_summary_suggests_review_and_keeps_hook(app_client, sqlite_engine, monkeypatch) -> None:
    def fake_hook_content(db, *, user_id, scenario, trigger, context=None):
        return [{"type": "text", "text": f"HOOK:{scenario}:{trigger}"}]

    monkeypatch.setattr("app.services.plan.dialog_hooks.build_plan_dialog_hook_content", fake_hook_content)
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_questions(db, point_ids=["408-DS-P2"], start_id=700)
        plan, task = _create_plan_task(db, point_ids=["408-DS-P2"])
        db.commit()
        task_id = str(task.id)
    _emit_home_plan_card(SessionLocal, home_thread_id=home_thread["id"], plan=plan, task=task)

    practice_response = _create_practice_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)
    assert practice_response.status_code == 200
    read_thread_stream(app_client, thread_id=practice_response.json()["id"])

    for _ in range(10):
        card = _latest_card(SessionLocal, card_type="question_card", state="active")
        response = post_card_action(
            app_client,
            card_id=card["card_id"],
            action_id="submit",
            payload={"selected": "C", "time_spent_ms": 100},
        )
        assert response.status_code == 200

    summary_card = _latest_card(SessionLocal, card_type="session_summary")
    plan_card = _latest_card(SessionLocal, card_type=PLAN_CARD_TYPE)
    plan_adjustment_card = _latest_card(SessionLocal, card_type=PLAN_ADJUSTMENT_CARD_TYPE)
    with SessionLocal() as db:
        messages = db.scalars(select(Message).where(Message.user_id == 42).order_by(Message.created_at.asc())).all()
        text_parts = [
            part.get("text")
            for message in messages
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("type") == "text"
        ]

    assert summary_card["payload"]["correct"] == 0
    assert summary_card["payload"]["next_suggestion"] == "建议先复盘「线性表 10 题练习」里的错题，再安排一次同主题复习。"
    assert summary_card["payload"]["review_task_candidate"]["candidate_id"] == (
        plan_adjustment_card["payload"]["candidates"][0]["candidate_id"]
    )
    assert plan_adjustment_card["payload"]["pending_count"] == 1
    assert "HOOK:low_practice_score:learning_activity_created" in text_parts
    assert plan_card["payload"]["tasks"][0]["completed"] is True


def test_low_practice_review_suggestion_can_be_adopted_and_started(app_client, sqlite_engine, monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.plan.dialog_hooks.build_plan_dialog_hook_content",
        lambda *args, **kwargs: [{"type": "text", "text": "HOOK"}],
    )
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        questions = _seed_questions(db, point_ids=["408-DS-P3"], start_id=720)
        plan, task = _create_plan_task(db, point_ids=["408-DS-P3"])
        plan.is_active = True
        db.commit()
        task_id = str(task.id)
        seeded_question_uids = {question.question_uid for question in questions}
    _emit_home_plan_card(SessionLocal, home_thread_id=home_thread["id"], plan=plan, task=task)

    practice_response = _create_practice_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)
    assert practice_response.status_code == 200
    read_thread_stream(app_client, thread_id=practice_response.json()["id"])

    for _ in range(10):
        card = _latest_card(SessionLocal, card_type="question_card", state="active")
        response = post_card_action(
            app_client,
            card_id=card["card_id"],
            action_id="submit",
            payload={"selected": "C", "time_spent_ms": 100},
        )
        assert response.status_code == 200

    summary_card = _latest_card(SessionLocal, card_type="session_summary")
    action_ids = [action["action_id"] for action in summary_card["actions"]]
    assert "adopt_review_suggestion" in action_ids
    expected_wrong_uids = summary_card["payload"]["wrong_question_uids"]
    assert set(expected_wrong_uids) == seeded_question_uids
    assert summary_card["payload"]["review_task_candidate"]["question_uids"] == expected_wrong_uids
    candidate_id = summary_card["payload"]["review_task_candidate"]["candidate_id"]
    assert candidate_id

    adopt_response = post_card_action(
        app_client,
        card_id=summary_card["card_id"],
        action_id="adopt_review_suggestion",
    )

    assert adopt_response.status_code == 200
    review_task_id = adopt_response.json()["result"]["plan_task_id"]
    patched_summary = _latest_card(SessionLocal, card_type="session_summary")
    patched_plan = _latest_card(SessionLocal, card_type=PLAN_CARD_TYPE)
    patched_adjustment_card = _latest_card(SessionLocal, card_type=PLAN_ADJUSTMENT_CARD_TYPE)
    assert [action["action_id"] for action in patched_summary["actions"]] == ["back_to_home"]
    assert patched_summary["payload"]["review_task_candidate"] is None
    assert patched_adjustment_card["state"] == "completed"
    assert patched_adjustment_card["payload"]["candidates"] == []
    assert any(task["id"] == review_task_id and task["task_type"] == "review" for task in patched_plan["payload"]["tasks"])

    review_response = app_client.post(
        "/api/v1/threads",
        json={
            "kind": "review",
            "client": "web",
            "parent_thread_id": home_thread["id"],
            "ref": {"plan_task_id": review_task_id},
        },
        headers=auth_headers(),
    )
    assert review_response.status_code == 200
    read_thread_stream(app_client, thread_id=review_response.json()["id"])
    review_question_card = _latest_card(SessionLocal, card_type="question_card", state="active")
    assert review_question_card["payload"]["context"] == "review"
    assert review_question_card["payload"]["question_uid"] in expected_wrong_uids

    with SessionLocal() as db:
        review_task = db.scalar(select(PlanTask).where(PlanTask.id == UUID(review_task_id)))
        candidate = db.scalar(select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == UUID(candidate_id)))
    assert review_task.task_source == "ad_hoc"
    assert review_task.source == "plan_policy_low_practice_score"
    assert review_task.ref_json["candidate_id"] == candidate_id
    assert review_task.ref_json["wrong_question_uids"] == expected_wrong_uids
    assert candidate.status == "adopted"
    assert str(candidate.adopted_plan_task_id) == review_task_id


def test_adopt_review_suggestion_is_idempotent_by_candidate(sqlite_engine) -> None:
    from app.services.plan.review_suggestions import adopt_review_suggestion

    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan, task = _create_plan_task(db, point_ids=["408-DS-P4"])
        plan.is_active = True
        db.flush()
        candidate_row = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "source": "plan_policy_low_practice_score",
                "session_id": "practice-session-duplicate",
                "source_plan_task_id": str(task.id),
                "section": "DS",
                "question_uids": ["q-duplicate"],
                "wrong_question_uids": ["q-duplicate"],
                "point_ids": ["408-DS-P4"],
                "title": "复习：线性表 10 题练习",
                "estimated_minutes": 20,
                "target_date_policy": "tomorrow",
                "accuracy": 0.0,
            },
        )
        card = {"payload": {"review_task_candidate": serialize_plan_candidate(candidate_row)}}

        first = adopt_review_suggestion(db, user_id=42, card=card)
        second = adopt_review_suggestion(db, user_id=42, card=card)
        count = db.scalar(
            select(func.count())
            .select_from(PlanTask)
            .where(PlanTask.source == "plan_policy_low_practice_score")
        )

    assert first["plan_task_id"] == second["plan_task_id"]
    assert second["duplicate"] is True
    assert count == 1


def test_adopt_review_suggestion_rejects_without_active_plan(sqlite_engine) -> None:
    from fastapi import HTTPException

    from app.services.plan.review_suggestions import adopt_review_suggestion

    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        candidate_row = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-session-no-plan",
                "question_uids": ["q-no-plan"],
                "wrong_question_uids": ["q-no-plan"],
            },
        )
        with pytest.raises(HTTPException) as exc_info:
            adopt_review_suggestion(
                db,
                user_id=42,
                card={"payload": {"review_task_candidate": serialize_plan_candidate(candidate_row)}},
            )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "active_plan_not_found"


def test_adopt_review_suggestion_rejects_when_tomorrow_is_outside_active_plan(sqlite_engine) -> None:
    from fastapi import HTTPException

    from app.services.plan.review_suggestions import adopt_review_suggestion

    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        today = date.today()
        plan = StudyPlan(user_id=42, valid_from=today, valid_to=today, is_active=True)
        db.add(plan)
        db.flush()
        candidate_row = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-session-outside-plan",
                "question_uids": ["q-outside-plan"],
                "wrong_question_uids": ["q-outside-plan"],
            },
        )
        with pytest.raises(HTTPException) as exc_info:
            adopt_review_suggestion(
                db,
                user_id=42,
                card={"payload": {"review_task_candidate": serialize_plan_candidate(candidate_row)}},
            )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "target_date_out_of_plan"


def test_adopt_review_suggestion_rejects_dismissed_candidate(sqlite_engine) -> None:
    from fastapi import HTTPException

    from app.services.plan.review_suggestions import adopt_review_suggestion

    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan, _task = _create_plan_task(db, point_ids=["408-DS-P4"])
        plan.is_active = True
        candidate_row = upsert_review_task_candidate(
            db,
            user_id=42,
            payload={
                "session_id": "practice-session-dismissed",
                "question_uids": ["q-dismissed"],
                "wrong_question_uids": ["q-dismissed"],
            },
        )
        candidate_row.status = "dismissed"
        db.flush()

        with pytest.raises(HTTPException) as exc_info:
            adopt_review_suggestion(
                db,
                user_id=42,
                card={"payload": {"review_task_candidate": serialize_plan_candidate(candidate_row)}},
            )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "plan_candidate_dismissed"


def test_directed_review_rejects_unavailable_candidate_items(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        plan, _task = _create_plan_task(db, point_ids=["408-DS-P5"])
        plan.is_active = True
        review_task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=date.today() + timedelta(days=1),
            section="DS",
            task_type="review",
            task_source="ad_hoc",
            source="plan_policy_low_practice_score",
            ref_json={
                "source": "plan_policy_low_practice_score",
                "session_id": "practice-session-missing-items",
                "wrong_question_uids": ["missing-question"],
                "point_ids": ["408-DS-P5"],
                "accuracy": 0.0,
            },
            point_ids=["408-DS-P5"],
            estimated_minutes=20,
            title="复习：线性表 10 题练习",
            sort_order=2,
        )
        db.add(review_task)
        db.commit()
        review_task_id = str(review_task.id)

    response = app_client.post(
        "/api/v1/threads",
        json={
            "kind": "review",
            "client": "web",
            "parent_thread_id": home_thread["id"],
            "ref": {"plan_task_id": review_task_id},
        },
        headers=auth_headers(),
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "directed_review_items_unavailable"


def test_directed_review_accepts_multi_signal_review_candidate_source(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        questions = _seed_questions(db, point_ids=["408-DS-P6"], start_id=680)
        plan, _task = _create_plan_task(db, point_ids=["408-DS-P6"])
        plan.is_active = True
        item = WrongBookItem(
            user_id=42,
            exam_code="408",
            question_uid=questions[0].question_uid,
            year=2026,
            question_id=questions[0].question_id,
            count=1,
            next_review_at=datetime.now(UTC) + timedelta(days=7),
            mastered=False,
            removed_at=None,
            last_triggered_at=datetime.now(UTC),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        review_task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=date.today() + timedelta(days=1),
            section="DS",
            task_type="review",
            task_source="ad_hoc",
            source="plan_policy_review_candidate",
            ref_json={
                "source": "plan_policy_consecutive_low_score",
                "candidate_id": "candidate-consecutive",
                "wrong_question_uids": [questions[0].question_uid],
                "point_ids": ["408-DS-P6"],
            },
            point_ids=["408-DS-P6"],
            estimated_minutes=20,
            title="连续低分复盘",
            sort_order=2,
        )
        db.add_all([item, review_task])
        db.commit()
        review_task_id = str(review_task.id)

    response = app_client.post(
        "/api/v1/threads",
        json={
            "kind": "review",
            "client": "web",
            "parent_thread_id": home_thread["id"],
            "ref": {"plan_task_id": review_task_id},
        },
        headers=auth_headers(),
    )

    assert response.status_code == 200
    read_thread_stream(app_client, thread_id=response.json()["id"])
    card = _latest_card(SessionLocal, card_type="question_card", state="active")
    assert card["payload"]["question_uid"] == questions[0].question_uid


def test_directed_review_accepts_group_candidate_union_items(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        questions = _seed_questions(db, point_ids=["ds.linear.array"], start_id=690)
        plan, _task = _create_plan_task(db, point_ids=["ds.linear.array"])
        plan.is_active = True
        now = datetime.now(UTC)
        items = [
            WrongBookItem(
                user_id=42,
                exam_code="408",
                question_uid=questions[index].question_uid,
                year=2026,
                question_id=questions[index].question_id,
                count=1,
                next_review_at=now + timedelta(days=7),
                mastered=False,
                removed_at=None,
                last_triggered_at=now,
                created_at=now,
                updated_at=now,
            )
            for index in range(2)
        ]
        review_task = PlanTask(
            plan_id=plan.id,
            user_id=42,
            date=date.today() + timedelta(days=1),
            section="DS",
            task_type="review",
            task_source="ad_hoc",
            source="plan_policy_review_point_group",
            ref_json={
                "source": "plan_policy_review_point_group",
                "candidate_id": "candidate-review-group",
                "wrong_question_uids": [questions[0].question_uid, questions[1].question_uid],
                "point_ids": ["ds.linear.array"],
            },
            point_ids=["ds.linear.array"],
            estimated_minutes=20,
            title="复习：数组与顺序表",
            sort_order=2,
        )
        db.add_all([*items, review_task])
        db.commit()
        review_task_id = str(review_task.id)

    response = app_client.post(
        "/api/v1/threads",
        json={
            "kind": "review",
            "client": "web",
            "parent_thread_id": home_thread["id"],
            "ref": {"plan_task_id": review_task_id},
        },
        headers=auth_headers(),
    )

    assert response.status_code == 200
    read_thread_stream(app_client, thread_id=response.json()["id"])
    card = _latest_card(SessionLocal, card_type="question_card", state="active")
    with SessionLocal() as db:
        session = db.scalar(select(ReviewSession).where(ReviewSession.thread_id == UUID(response.json()["id"])))

    assert card["payload"]["question_uid"] == questions[0].question_uid
    assert session.total_questions == 2
    assert session.strategy_json["question_uids"] == [questions[0].question_uid, questions[1].question_uid]


def test_practice_submit_rejects_finished_session_with_card_state_invalid(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_questions(db, point_ids=["408-DS-P1"], start_id=550)
        _plan, task = _create_plan_task(db, point_ids=["408-DS-P1"])
        db.commit()
        task_id = str(task.id)

    practice_response = _create_practice_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)
    assert practice_response.status_code == 200
    read_thread_stream(app_client, thread_id=practice_response.json()["id"])
    card = _latest_card(SessionLocal, card_type="question_card", state="active")

    with SessionLocal() as db:
        session = db.scalar(select(PracticeSession).where(PracticeSession.id == UUID(card["payload"]["session_id"])))
        session.status = "finished"
        session.finished_at = datetime.now(UTC)
        db.commit()

    response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "card_state_invalid"


def test_practice_wrong_book_keeps_metadata_and_mastery_confidence(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(random, "shuffle", lambda _items: None)
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        questions = _seed_questions(db, point_ids=["408-DS-P1"], start_id=600)
        _plan, task = _create_plan_task(db, point_ids=["408-DS-P1"])
        db.add(
            WrongBookItem(
                user_id=42,
                exam_code="LEGACY",
                question_uid=questions[0].question_uid,
                year=1999,
                question_id=999,
                count=2,
                last_triggered_at=datetime.now(UTC),
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        db.add(
            UserKnowledgeState(
                user_id=42,
                point_id="408-DS-P1",
                mastery_score=Decimal("0.500"),
                confidence=Decimal("0.900"),
                last_activity_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        db.commit()
        task_id = str(task.id)

    practice_response = _create_practice_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)
    assert practice_response.status_code == 200
    read_thread_stream(app_client, thread_id=practice_response.json()["id"])
    card = _latest_card(SessionLocal, card_type="question_card", state="active")

    response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="submit",
        payload={"selected": "B", "time_spent_ms": 100},
    )

    assert response.status_code == 200
    with SessionLocal() as db:
        wrong_book = db.scalar(select(WrongBookItem).where(WrongBookItem.user_id == 42))
        mastery = db.scalar(select(UserKnowledgeState).where(UserKnowledgeState.user_id == 42))

    assert wrong_book.exam_code == "LEGACY"
    assert wrong_book.year == 1999
    assert wrong_book.question_id == 999
    assert wrong_book.count == 3
    assert mastery.confidence == Decimal("0.900")


def test_practice_submit_forced_error_rolls_back_attempt_and_card(app_client, sqlite_engine, monkeypatch) -> None:
    from app.core.config import settings

    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    with SessionLocal() as db:
        _seed_questions(db, point_ids=["408-DS-P1"], start_id=500)
        _plan, task = _create_plan_task(db, point_ids=["408-DS-P1"])
        db.commit()
        task_id = str(task.id)

    practice_response = _create_practice_thread(app_client, home_thread_id=home_thread["id"], plan_task_id=task_id)
    assert practice_response.status_code == 200
    read_thread_stream(app_client, thread_id=practice_response.json()["id"])
    card = _latest_card(SessionLocal, card_type="question_card", state="active")

    monkeypatch.setattr(settings, "agent_force_action_error", "practice_question.submit")
    response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
    )

    assert response.status_code == 500
    with SessionLocal() as db:
        attempt_count = db.scalar(select(func.count()).select_from(QuestionAttempt))
        messages = db.scalars(select(Message).where(Message.user_id == 42)).all()
        card_states = [
            part.get("state")
            for message in messages
            for part in (message.content or [])
            if isinstance(part, dict) and part.get("card_id") == card["card_id"]
        ]
    assert attempt_count == 0
    assert card_states == ["active"]
