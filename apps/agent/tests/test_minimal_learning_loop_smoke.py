from __future__ import annotations

from datetime import date, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select

from app.cards.plan_card import PLAN_CARD_TYPE
from app.models import (
    LearningActivity,
    Message,
    PlanTask,
    PracticeSession,
    Question,
    QuestionAttempt,
    StudyPlan,
    Thread,
    UserKnowledgeState,
    WrongBookItem,
)
from app.services.plan import build_plan_card_from_plan
from app.services.thread_events import emit_assistant_message
from tests.helpers import auth_headers, create_home_thread, post_card_action, read_thread_stream


def _options() -> list[dict]:
    return [
        {"key": "A", "text": "选项 A"},
        {"key": "B", "text": "选项 B"},
        {"key": "C", "text": "选项 C"},
        {"key": "D", "text": "选项 D"},
    ]


def _seed_questions(db, *, point_ids: list[str], count: int = 10, start_id: int = 8800) -> list[Question]:
    questions: list[Question] = []
    for index in range(count):
        sequence = index + 1
        question = Question(
            id=start_id + index,
            question_uid=f"loop-ds-{start_id + index}",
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
            title=f"DS 最小闭环题 {sequence}",
            stem=f"DS 最小闭环题干 {sequence}",
            analysis=f"解析 {sequence}",
            point_ids=list(point_ids),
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


def _create_active_practice_task(db, *, point_ids: list[str]) -> tuple[StudyPlan, PlanTask]:
    today = date.today()
    plan = StudyPlan(
        user_id=42,
        valid_from=today,
        valid_to=today + timedelta(days=6),
        is_active=True,
        generation_context_json={"rationale": "测试计划"},
    )
    db.add(plan)
    db.flush()
    task = PlanTask(
        plan_id=plan.id,
        user_id=42,
        date=today,
        section="DS",
        task_type="practice",
        task_source="auto",
        point_ids=list(point_ids),
        estimated_minutes=30,
        title="线性表 10 题练习",
        narrative="完成 10 题。",
        sort_order=1,
    )
    db.add(task)
    db.flush()
    return plan, task


def _emit_home_plan_card(SessionLocal, *, home_thread_id: str, plan_id: UUID, task_id: UUID) -> None:
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(str(home_thread_id))))
        plan = db.scalar(select(StudyPlan).where(StudyPlan.id == plan_id))
        task = db.scalar(select(PlanTask).where(PlanTask.id == task_id))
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


def test_408_agent_minimal_learning_loop_smoke(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home_thread = create_home_thread(app_client)
    point_ids = ["408-DS-PHASE2H"]
    with SessionLocal() as db:
        _seed_questions(db, point_ids=point_ids)
        plan, task = _create_active_practice_task(db, point_ids=point_ids)
        db.commit()
        plan_id = plan.id
        task_id = task.id

    _emit_home_plan_card(SessionLocal, home_thread_id=home_thread["id"], plan_id=plan_id, task_id=task_id)
    practice_response = _create_practice_thread(
        app_client,
        home_thread_id=home_thread["id"],
        plan_task_id=str(task_id),
    )
    assert practice_response.status_code == 200
    read_thread_stream(app_client, thread_id=practice_response.json()["id"])

    for _ in range(10):
        card = _latest_card(SessionLocal, card_type="question_card", state="active")
        response = post_card_action(
            app_client,
            card_id=card["card_id"],
            action_id="submit",
            payload={"selected": "A", "time_spent_ms": 100},
            idempotency_key=uuid4(),
        )
        assert response.status_code == 200

    submitted_question = _latest_card(SessionLocal, card_type="question_card", state="submitted")
    summary_card = _latest_card(SessionLocal, card_type="session_summary")
    plan_card = _latest_card(SessionLocal, card_type=PLAN_CARD_TYPE)
    wrong_book_card = _latest_card(SessionLocal, card_type="wrong_book_card")

    assert submitted_question["payload"]["submitted"] is True
    assert summary_card["state"] == "active"
    assert summary_card["payload"]["total"] == 10
    assert summary_card["payload"]["correct"] == 5
    assert summary_card["payload"]["accuracy"] == 0.5
    assert summary_card["payload"]["wrong_book_added"] == 5
    assert plan_card["payload"]["tasks"][0]["completed"] is True
    assert wrong_book_card["payload"]["total_open_count"] == 5
    assert wrong_book_card["payload"]["recent_added_count"] == 5

    with SessionLocal() as db:
        session = db.scalar(select(PracticeSession).where(PracticeSession.plan_task_id == task_id))
        attempt_count = db.scalar(select(func.count()).select_from(QuestionAttempt).where(QuestionAttempt.session_id == session.id))
        wrong_count = db.scalar(select(func.count()).select_from(WrongBookItem).where(WrongBookItem.user_id == 42))
        mastery_count = db.scalar(select(func.count()).select_from(UserKnowledgeState).where(UserKnowledgeState.user_id == 42))
        activity = db.scalar(select(LearningActivity).where(LearningActivity.type == "practice_session"))
        task_row = db.scalar(select(PlanTask).where(PlanTask.id == task_id))

    assert session.status == "finished"
    assert session.correct_count == 5
    assert session.finished_at is not None
    assert session.total_time_ms == 1000
    assert attempt_count == 10
    assert wrong_count == 5
    assert mastery_count >= 1
    assert activity.ref_type == "plan_task"
    assert activity.ref_id == str(task_id)
    assert activity.duration_ms == 1000
    assert task_row.status == "done"
    assert task_row.completed_at is not None
