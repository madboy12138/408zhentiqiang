from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.generators import QuestionGenerator, QuestionInput
from app.models import PracticeSession, Question, Thread, ThreadEvent
from app.orchestrator import deferred_queue
from app.orchestrator.graph import build_agent_graph
from app.services.thread_events import emit_assistant_message
from tests.helpers import post_card_action


@pytest.fixture()
def redis_session_state(monkeypatch):
    pytest.importorskip("redis")
    from app.orchestrator.nodes import immersion as immersion_node
    from app.state.redis_client import SessionState, SessionStateError

    namespace = f"kaoyan-agent-tests:{uuid.uuid4()}"
    state = SessionState.from_url(
        settings.redis_url,
        namespace=namespace,
        immersion_lock_ttl_seconds=30,
    )
    try:
        state.ping()
    except SessionStateError as exc:
        pytest.skip(f"Redis is not available: {exc}")

    monkeypatch.setattr(deferred_queue, "get_session_state", lambda: state)
    monkeypatch.setattr(immersion_node, "get_session_state", lambda: state)
    yield state
    for key in state.redis.scan_iter(f"{namespace}:*"):
        state.redis.delete(key)


def _patch_persist_session(monkeypatch, SessionLocal) -> None:
    from app.orchestrator.nodes import persist as persist_node

    monkeypatch.setattr(persist_node, "SessionLocal", SessionLocal)


def _options() -> list[dict]:
    return [
        {"key": "A", "text": "选项 A"},
        {"key": "B", "text": "选项 B"},
        {"key": "C", "text": "选项 C"},
        {"key": "D", "text": "选项 D"},
    ]


def _seed_question_submit_flow(SessionLocal) -> tuple[str, dict]:
    with SessionLocal() as db:
        home = Thread(user_id=42, kind="home")
        practice_thread = Thread(user_id=42, kind="practice")
        db.add_all([home, practice_thread])
        db.flush()

        question = Question(
            id=9101,
            question_uid="phase5-drain-question-1",
            exam_code="408",
            year=2026,
            question_id=9101,
            answer_type="single_choice",
            question_type="choice",
            scorer_key="",
            rubric_template_key="",
            rubric_template_version="",
            result_view_key="",
            section="ds",
            score=2,
            title="Phase5 练习题",
            stem="顺序表随机访问的时间复杂度是？",
            analysis="顺序表支持按下标直接访问。",
            point_ids=["408-DS-2-1"],
            options=_options(),
            answer="A",
            sub_questions=[],
            grading_rubric={},
            grading_rubric_draft={},
        )
        db.add(question)
        db.flush()

        session = PracticeSession(
            user_id=42,
            thread_id=practice_thread.id,
            plan_task_id=None,
            section="ds",
            mode="study",
            total_questions=1,
            correct_count=0,
            total_time_ms=0,
            status="in_progress",
            strategy_json={"strategy": "phase5", "question_uids": [question.question_uid]},
        )
        db.add(session)
        db.flush()

        card = QuestionGenerator().generate_question_card(
            QuestionInput(
                context="practice",
                mode="practice",
                session_id=str(session.id),
                sequence_number=1,
                total_questions=1,
                question_uid=question.question_uid,
                exam_code=question.exam_code,
                section="DS",
                title=question.title,
                stem=question.stem,
                options=question.options,
                point_ids=question.point_ids,
            )
        )
        emit_assistant_message(db, thread=practice_thread, content=[card])
        db.commit()
        return str(home.id), card


def _home_text_messages(SessionLocal, *, home_thread_id: str) -> list[str]:
    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent)
            .where(
                ThreadEvent.thread_id == uuid.UUID(home_thread_id),
                ThreadEvent.event_name == "content.delta",
            )
            .order_by(ThreadEvent.seq.asc())
        ).all()
        return [
            str(event.payload.get("text_delta") or event.payload.get("text") or "")
            for event in events
            if isinstance(event.payload, dict) and event.payload.get("type") == "text"
        ]


def test_deferred_queue_enqueues_drains_in_original_order(redis_session_state):
    first_depth = deferred_queue.enqueue_deferred_event(42, {"user_id": 42, "sequence": 1})
    second_depth = deferred_queue.enqueue_deferred_event(42, {"user_id": 42, "sequence": 2})

    assert first_depth == 1
    assert second_depth == 2
    stats = deferred_queue.deferred_queue_stats(42)
    assert stats["depth"] == 2
    assert stats["channel"].endswith(":deferred_events:42")

    events = deferred_queue.drain_deferred_queue(42)

    assert [event["sequence"] for event in events] == [1, 2]
    assert deferred_queue.deferred_queue_depth(42) == 0


def test_graph_defer_enqueues_two_blocked_events_in_original_order(redis_session_state):
    from app.state.redis_client import ImmersionLock

    redis_session_state.set_immersion_lock(
        ImmersionLock(user_id=42, card_id="question-card-1", thread_id="thread-1")
    )
    graph = build_agent_graph()

    graph.invoke(
        {
            "user_id": 42,
            "thread_id": "home-thread-1",
            "event_type": "proactive",
            "chat_message": "first blocked event",
        }
    )
    graph.invoke(
        {
            "user_id": 42,
            "thread_id": "home-thread-1",
            "event_type": "scheduler",
            "chat_message": "second blocked event",
        }
    )

    assert deferred_queue.deferred_queue_depth(42) == 2
    events = deferred_queue.drain_deferred_queue(42)
    assert [event["chat_message"] for event in events] == [
        "first blocked event",
        "second blocked event",
    ]


def test_defer_node_emits_sse_notification_for_system_push(redis_session_state):
    from app.state.redis_client import ImmersionLock

    redis_session_state.set_immersion_lock(
        ImmersionLock(user_id=42, card_id="question-card-1", thread_id="thread-1")
    )
    graph = build_agent_graph()

    result = graph.invoke(
        {
            "user_id": 42,
            "thread_id": "home-thread-1",
            "event_type": "proactive",
            "source": "proactive",
            "target_card_type": "concept_explanation_card",
            "chat_message": "system wants to push a concept card",
        }
    )

    assert result["deferred"] is True
    events = result.get("persisted_events") or []
    assert len(events) == 1
    notification = events[0]
    assert notification["event_name"] == "card.deferred"
    payload = notification["payload"]
    assert payload["user_id"] == 42
    assert payload["queue_depth"] == 1
    assert payload["target_card_type"] == "concept_explanation_card"
    assert payload["blocking_card_id"] == "question-card-1"
    assert payload["reason"].startswith("immersion_lock")
    assert "deferred_at" in payload


def test_defer_node_emits_queued_event_for_user_action(redis_session_state):
    from app.state.redis_client import ImmersionLock

    redis_session_state.set_immersion_lock(
        ImmersionLock(user_id=42, card_id="question-card-1", thread_id="thread-1")
    )
    graph = build_agent_graph()

    result = graph.invoke(
        {
            "user_id": 42,
            "thread_id": "home-thread-1",
            "source": "user_action",
            "event_type": "card_action",
            "source_card_id": "some-other-card",
            "chat_message": "please help me review wrong book",
        }
    )

    events = result.get("persisted_events") or []
    assert len(events) == 1
    assert events[0]["event_name"] == "card.queued"
    assert events[0]["payload"]["source"] == "user_action"


def test_deferred_queue_drain_continues_after_replay_failure(redis_session_state):
    calls = []

    class FakeGraph:
        def invoke(self, event):
            calls.append(event["sequence"])
            if event["sequence"] == "bad":
                raise RuntimeError("boom")

    for sequence in (1, "bad", 2):
        deferred_queue.enqueue_deferred_event(42, {"user_id": 42, "sequence": sequence})

    result = deferred_queue.drain_deferred_events(42, graph_factory=lambda: FakeGraph())

    assert calls == [1, "bad", 2]
    assert result.drained_count == 3
    assert result.replayed_count == 2
    assert result.failed_count == 1
    assert result.errors[0]["index"] == 1
    assert deferred_queue.deferred_queue_depth(42) == 0


def test_question_submit_releases_lock_and_replays_deferred_events_in_order(
    app_client,
    sqlite_engine,
    monkeypatch,
    redis_session_state,
):
    _, SessionLocal = sqlite_engine
    _patch_persist_session(monkeypatch, SessionLocal)
    home_thread_id, card = _seed_question_submit_flow(SessionLocal)

    from app.state.redis_client import ImmersionLock

    redis_session_state.set_immersion_lock(
        ImmersionLock(
            user_id=42,
            card_id=card["card_id"],
            thread_id=home_thread_id,
            source="practice",
        )
    )
    deferred_queue.enqueue_deferred_event(
        42,
        {
            "user_id": 42,
            "thread_id": home_thread_id,
            "event_type": "proactive",
            "chat_message": "first deferred message",
        },
    )
    deferred_queue.enqueue_deferred_event(
        42,
        {
            "user_id": 42,
            "thread_id": home_thread_id,
            "event_type": "proactive",
            "chat_message": "second deferred message",
        },
    )
    assert deferred_queue.deferred_queue_depth(42) == 2

    response = post_card_action(
        app_client,
        card_id=card["card_id"],
        action_id="submit",
        payload={"selected": "A", "time_spent_ms": 100},
    )

    assert response.status_code == 200
    assert redis_session_state.get_immersion_lock(42) is None
    assert deferred_queue.deferred_queue_depth(42) == 0
    assert _home_text_messages(SessionLocal, home_thread_id=home_thread_id) == [
        "first deferred message",
        "second deferred message",
    ]
