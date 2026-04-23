from __future__ import annotations

from uuid import uuid4

from app.api.v1 import threads as threads_api
from app.models import Message, Thread
from app.services import background_tasks, inline_service, turn_cancellation
from tests.helpers import auth_headers, create_home_thread, patch_inline_session_local


def setup_function(_function) -> None:
    turn_cancellation.reset_for_test()


def teardown_function(_function) -> None:
    turn_cancellation.reset_for_test()


def _seed_inline_thread(SessionLocal, *, user_id: int = 42) -> str:
    with SessionLocal() as db:
        parent = Thread(user_id=user_id, kind="home")
        db.add(parent)
        db.flush()
        inline = Thread(user_id=user_id, kind="inline", parent_thread_id=parent.id)
        db.add(inline)
        db.flush()
        db.add(
            Message(
                thread_id=inline.id,
                user_id=user_id,
                role="system",
                content=[],
                meta={"context_snapshot": {"source": "home"}},
            )
        )
        db.commit()
        return str(inline.id)


def test_registry_register_set_and_unregister_contract() -> None:
    thread_id = uuid4()
    event = turn_cancellation.register(thread_id)
    assert event.is_set() is False
    assert turn_cancellation.is_cancelled(thread_id) is False

    assert turn_cancellation.cancel(thread_id) is True
    assert event.is_set() is True
    assert turn_cancellation.is_cancelled(thread_id) is True

    # Second cancel is idempotent: event already set.
    assert turn_cancellation.cancel(thread_id) is False

    turn_cancellation.unregister(thread_id)
    assert turn_cancellation.is_cancelled(thread_id) is False
    assert turn_cancellation.cancel(thread_id) is False


def test_registry_preserves_pending_cancel_before_register() -> None:
    thread_id = uuid4()

    assert turn_cancellation.request_cancel(thread_id) is True
    event = turn_cancellation.register(thread_id)

    assert event.is_set() is True
    assert turn_cancellation.is_cancelled(thread_id) is True
    assert turn_cancellation.cancel(thread_id) is False

    turn_cancellation.unregister(thread_id)
    assert turn_cancellation.is_cancelled(thread_id) is False


def _open_inline_thread(sqlite_engine, monkeypatch) -> str:
    _engine, SessionLocal = sqlite_engine
    patch_inline_session_local(monkeypatch, SessionLocal)
    monkeypatch.setattr(background_tasks, "submit", lambda _coro_factory: None)
    return _seed_inline_thread(SessionLocal)


def test_cancel_endpoint_returns_404_for_unknown_thread(app_client) -> None:
    response = app_client.post(f"/api/v1/threads/{uuid4()}/turns:cancel", headers=auth_headers())
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "thread_not_found"


def test_cancel_endpoint_accepts_home_thread_when_idle(app_client) -> None:
    home = create_home_thread(app_client)
    response = app_client.post(f"/api/v1/threads/{home['id']}/turns:cancel", headers=auth_headers())
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "no_in_progress_turn"


def test_cancel_endpoint_rejects_when_no_in_progress_turn(app_client, sqlite_engine, monkeypatch) -> None:
    inline_thread_id = _open_inline_thread(sqlite_engine, monkeypatch)
    response = app_client.post(f"/api/v1/threads/{inline_thread_id}/turns:cancel", headers=auth_headers())
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "no_in_progress_turn"


def test_cancel_endpoint_signals_event_for_in_progress_turn(app_client, sqlite_engine, monkeypatch) -> None:
    inline_thread_id = _open_inline_thread(sqlite_engine, monkeypatch)
    post_response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "讲一下线性表"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )
    assert post_response.status_code == 200
    cancel_event = turn_cancellation.register(inline_thread_id)

    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/turns:cancel", headers=auth_headers()
    )
    assert response.status_code == 200
    body = response.json()
    assert body["thread_id"] == inline_thread_id
    assert body["cancelled"] is True
    assert cancel_event.is_set() is True

    # Second cancel inside the same in-progress turn returns cancelled=False but still 200.
    second = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/turns:cancel", headers=auth_headers()
    )
    assert second.status_code == 200
    assert second.json()["cancelled"] is False


def test_cancel_endpoint_preserves_request_before_runner_registers(
    app_client, sqlite_engine, monkeypatch
) -> None:
    inline_thread_id = _open_inline_thread(sqlite_engine, monkeypatch)
    post_response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "讲一下线性表"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )
    assert post_response.status_code == 200

    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/turns:cancel", headers=auth_headers()
    )
    assert response.status_code == 200
    assert response.json()["cancelled"] is True

    event = turn_cancellation.register(inline_thread_id)
    assert event.is_set() is True


def test_cancel_endpoint_returns_404_for_other_user_thread(app_client, sqlite_engine, monkeypatch) -> None:
    inline_thread_id = _open_inline_thread(sqlite_engine, monkeypatch)
    other_headers = auth_headers("other_user")
    response = app_client.post(f"/api/v1/threads/{inline_thread_id}/turns:cancel", headers=other_headers)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "thread_not_found"


def test_cancel_endpoint_imports_turn_cancellation_module() -> None:
    # Sanity: API module references the cancellation registry directly so future
    # refactors that drop the import surface get caught here.
    assert threads_api.turn_cancellation is turn_cancellation


def _stub_run_classifier(_query: str) -> dict:
    return {
        "intent_type": "learn_concept",
        "confidence": 0.94,
        "point_ids": ["ds.linear.array"],
        "normalized_query": "线性表",
        "out_of_scope": False,
    }


def _set_cancel_before_first_chunk(thread_id: str):
    async def fake_stream_chat_completion(**_kwargs):
        # Simulate cancel arriving while the first LLM chunk is still in flight.
        turn_cancellation.cancel(thread_id)
        from app.services import deepseek

        yield deepseek.StreamChunk(text_delta="部分回答片段。", finish_reason="stop")

    return fake_stream_chat_completion


def test_orchestrated_turn_user_cancelled_emits_stop_reason_and_skips_followup(
    app_client, sqlite_engine, monkeypatch
) -> None:
    import asyncio
    from sqlalchemy import select
    from uuid import UUID as _UUID

    from app.models import AdHocIntent, LearningActivity, Message, ThreadEvent

    _engine, SessionLocal = sqlite_engine
    patch_inline_session_local(monkeypatch, SessionLocal)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    inline_thread_id = _seed_inline_thread(SessionLocal)

    from app.services import deepseek

    monkeypatch.setattr(deepseek, "stream_chat_completion", _set_cancel_before_first_chunk(inline_thread_id))

    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "讲一下线性表"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )
    assert response.status_code == 200

    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent)
            .where(ThreadEvent.thread_id == _UUID(inline_thread_id))
            .order_by(ThreadEvent.seq.asc())
        ).all()
        assistant = db.scalar(
            select(Message).where(Message.thread_id == _UUID(inline_thread_id), Message.role == "assistant")
        )
        activity_count = db.scalar(select(LearningActivity).where(LearningActivity.user_id == 42))
        intent_count = db.scalar(select(AdHocIntent).where(AdHocIntent.user_id == 42))

    end_events = [event for event in events if event.event_name == "message.end" and event.message_id == assistant.id]
    assert len(end_events) == 1
    assert end_events[0].payload["stop_reason"] == "user_cancelled"
    followup_deltas = [
        event for event in events
        if event.event_name == "content.delta" and event.payload.get("type") == "followup_actions"
    ]
    assert followup_deltas == []
    # No tools were able to fire — assistant message has no learning evidence.
    assert activity_count is None
    assert intent_count is None
    assert turn_cancellation.is_cancelled(inline_thread_id) is False  # finally unregistered


def _seed_practice_inline_thread(SessionLocal, *, user_id: int = 42) -> str:
    with SessionLocal() as db:
        parent = Thread(user_id=user_id, kind="practice")
        db.add(parent)
        db.flush()
        inline = Thread(user_id=user_id, kind="inline", parent_thread_id=parent.id)
        db.add(inline)
        db.flush()
        db.add(
            Message(
                thread_id=inline.id,
                user_id=user_id,
                role="system",
                content=[],
                meta={"context_snapshot": {"source": "practice", "section": "DS"}},
            )
        )
        db.commit()
        return str(inline.id)


def test_inline_streaming_turn_user_cancelled_skips_learning_activity(
    app_client, sqlite_engine, monkeypatch
) -> None:
    import asyncio
    from sqlalchemy import select
    from uuid import UUID as _UUID

    from app.models import LearningActivity, Message, ThreadEvent
    from app.services import deepseek

    _engine, SessionLocal = sqlite_engine
    patch_inline_session_local(monkeypatch, SessionLocal)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    inline_thread_id = _seed_practice_inline_thread(SessionLocal)
    monkeypatch.setattr(deepseek, "stream_chat_completion", _set_cancel_before_first_chunk(inline_thread_id))

    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "继续讲讲这道题"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )
    assert response.status_code == 200

    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent)
            .where(ThreadEvent.thread_id == _UUID(inline_thread_id))
            .order_by(ThreadEvent.seq.asc())
        ).all()
        assistant = db.scalar(
            select(Message).where(Message.thread_id == _UUID(inline_thread_id), Message.role == "assistant")
        )
        activity_count = db.scalar(select(LearningActivity).where(LearningActivity.user_id == 42))

    end_events = [event for event in events if event.event_name == "message.end" and event.message_id == assistant.id]
    assert len(end_events) == 1
    assert end_events[0].payload["stop_reason"] == "user_cancelled"
    # Slice 6 path normally writes one LearningActivity on success — cancel must skip it.
    assert activity_count is None
    assert turn_cancellation.is_cancelled(inline_thread_id) is False
