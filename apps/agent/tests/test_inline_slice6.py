from __future__ import annotations

import asyncio
import threading
from uuid import UUID, uuid4

import anyio.to_thread
import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import func, select

from app.api.v1 import cards, health, me, onboarding, scheduler, snippet, threads
from app.core.config import AGENT_DEFAULT_TASK, llm_task_model, settings
from app.db.session import get_db
from app.models import LearningActivity, Message, Thread, ThreadEvent, WrongBookItem
from app.services import agent_runtime_service, background_tasks, deepseek, inline_service
from app.services.inline_service import ASK_AGENT_ACTION, FORCED_INLINE_ERROR_PARTIAL_TEXT
from tests.helpers import auth_headers, patch_inline_session_local, post_card_action


class _SyncASGIClient:
    def __init__(self, app: FastAPI) -> None:
        self._app = app

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def run_request() -> httpx.Response:
            transport = httpx.ASGITransport(app=self._app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                return await client.request(method, url, **kwargs)

        return asyncio.run(run_request())

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)


@pytest.fixture()
def app_client(sqlite_engine, monkeypatch):
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(settings, "sse_heartbeat_seconds", 0)

    async def direct_run_sync(func, *args, abandon_on_cancel=False, cancellable=None, limiter=None):
        result = []
        errors = []

        def run_func() -> None:
            try:
                result.append(func(*args))
            except BaseException as exc:
                errors.append(exc)

        thread = threading.Thread(target=run_func)
        thread.start()
        thread.join()
        if errors:
            raise errors[0]
        return result[0] if result else None

    monkeypatch.setattr(anyio.to_thread, "run_sync", direct_run_sync)
    app = FastAPI()
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(me.router, prefix="/api/v1")
    app.include_router(threads.router, prefix="/api/v1")
    app.include_router(cards.router, prefix="/api/v1")
    app.include_router(onboarding.router, prefix="/api/v1")
    app.include_router(snippet.router, prefix="/api/v1")
    app.include_router(scheduler.router, prefix="/api/v1")

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return _SyncASGIClient(app)


def _submitted_question_card(*, card_id: str | None = None, source: str = "practice", wrong_book_item_id: int | None = None) -> dict:
    return {
        "type": "card",
        "card_id": card_id or str(uuid4()),
        "card_type": "question_card",
        "card_version": "1.0",
        "state": "submitted",
        "payload": {
            "context": "review" if source == "review" else "practice",
            "mode": "practice",
            "session_id": str(uuid4()),
            "plan_task_id": str(uuid4()),
            "wrong_book_item_id": wrong_book_item_id,
            "sequence_number": 1,
            "total_questions": 1,
            "question_uid": f"{source}-inline-q1",
            "exam_code": "408",
            "section": "DS",
            "title": "线性表追问题",
            "stem": "为什么单链表插入通常需要先找到前驱结点？",
            "options": [
                {"key": "A", "text": "需要定位前驱结点"},
                {"key": "B", "text": "一定能随机访问"},
                {"key": "C", "text": "不需要修改指针"},
                {"key": "D", "text": "和顺序表相同"},
            ],
            "point_ids": ["408-DS-2-1"],
            "previous_attempt": {"selected": "B", "submitted_at": "2026-04-20T12:00:00+00:00", "review_count": 1}
            if source == "review"
            else None,
            "submitted": True,
            "selected": "A",
            "correct": True,
            "answer": "A",
            "correct_answer": "A",
            "analysis": "单链表插入本身改指针是 O(1)，但按位置插入要先顺序找到前驱结点。",
            "time_spent_ms": 100,
        },
        "actions": [ASK_AGENT_ACTION],
        "meta": {"source": "system", "journey": "journey_7_inline_question", "exam_code": "408"},
    }


def _create_parent_card(SessionLocal, *, kind: str = "practice", source: str = "practice") -> tuple[str, str]:
    with SessionLocal() as db:
        home = Thread(user_id=42, kind="home", parent_thread_id=None, title=None)
        db.add(home)
        db.flush()
        parent = Thread(user_id=42, kind=kind, parent_thread_id=home.id, title="父会话")
        db.add(parent)
        db.flush()
        wrong_book_item_id = None
        if source == "review":
            item = WrongBookItem(
                user_id=42,
                exam_code="408",
                question_uid="review-inline-q1",
                year=2026,
                question_id=1,
                count=1,
                review_count=2,
                consecutive_correct=1,
            )
            db.add(item)
            db.flush()
            wrong_book_item_id = int(item.id)
        card = _submitted_question_card(source=source, wrong_book_item_id=wrong_book_item_id)
        db.add(Message(thread_id=parent.id, user_id=42, role="assistant", content=[card], meta={}))
        db.commit()
        return str(card["card_id"]), str(parent.id)


def _create_parent_with_cards(SessionLocal, *, cards: list[dict]) -> str:
    with SessionLocal() as db:
        home = Thread(user_id=42, kind="home", parent_thread_id=None, title=None)
        db.add(home)
        db.flush()
        parent = Thread(user_id=42, kind="practice", parent_thread_id=home.id, title="多题父会话")
        db.add(parent)
        db.flush()
        db.add(Message(thread_id=parent.id, user_id=42, role="assistant", content=cards, meta={}))
        db.commit()
        return str(parent.id)


def _ask_agent(app_client, *, card_id: str):
    return post_card_action(app_client, card_id=card_id, action_id="ask_agent")


def _run_background_inline(monkeypatch, SessionLocal, chunks=None) -> None:
    patch_inline_session_local(monkeypatch, SessionLocal)

    def run_now(coro_factory):
        asyncio.run(coro_factory())

    async def fake_stream_chat_completion(**_kwargs):
        for chunk in chunks or [
            deepseek.StreamChunk(text_delta="单链表插入"),
            deepseek.StreamChunk(text_delta="要先定位前驱。", usage={"prompt": 3, "completion": 4}),
        ]:
            yield chunk

    monkeypatch.setattr(background_tasks, "submit", run_now)
    monkeypatch.setattr(deepseek, "stream_chat_completion", fake_stream_chat_completion)


def _patch_v2_session_local(monkeypatch, SessionLocal) -> None:
    patch_inline_session_local(monkeypatch, SessionLocal)
    from app.orchestrator.nodes import persist as persist_module

    monkeypatch.setattr(agent_runtime_service, "SessionLocal", SessionLocal)
    monkeypatch.setattr(persist_module, "SessionLocal", SessionLocal)


def _create_home_user_turn(SessionLocal, *, text: str = "今天学什么") -> tuple[str, str]:
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="home", parent_thread_id=None, title=None)
        db.add(thread)
        db.flush()
        message = Message(
            thread_id=thread.id,
            user_id=42,
            role="user",
            content=[{"type": "text", "text": text}],
            meta={"context_snapshot": {"source": "home"}},
        )
        db.add(message)
        db.commit()
        return str(thread.id), str(message.id)


def _read_sse_events(response) -> list[dict]:
    events = []
    for raw_event in response.text.strip().split("\n\n"):
        if not raw_event.strip() or raw_event.startswith(":"):
            continue
        event = {"id": None, "event": None, "data": ""}
        for line in raw_event.splitlines():
            if line.startswith("id: "):
                event["id"] = line[4:]
            elif line.startswith("event: "):
                event["event"] = line[7:]
            elif line.startswith("data: "):
                event["data"] = line[6:]
        events.append(event)
    return events


def test_agent_runtime_v2_reuses_placeholder_for_chat_message_and_finalizes(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_v2_session_local(monkeypatch, SessionLocal)
    thread_id, user_message_id = _create_home_user_turn(SessionLocal)

    class FakeGraph:
        def invoke(self, state):
            with pytest.raises(RuntimeError, match="no running event loop"):
                asyncio.get_running_loop()
            from app.orchestrator.nodes.persist import persist_node

            assert state["placeholder_message_id"]
            update = persist_node({**state, "chat_message": "v2 回复"})
            return {**state, "chat_message": "v2 回复", **update}

    monkeypatch.setattr(agent_runtime_service, "build_agent_graph", lambda: FakeGraph())

    asyncio.run(
        agent_runtime_service.run_agent_runtime_v2_turn(
            thread_id=thread_id,
            user_id=42,
            user_message_id=user_message_id,
        )
    )

    with SessionLocal() as db:
        assistant_messages = db.scalars(
            select(Message).where(Message.thread_id == UUID(thread_id), Message.role == "assistant")
        ).all()
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()

    assert len(assistant_messages) == 1
    assistant = assistant_messages[0]
    assert assistant.content == [{"type": "text", "text": "v2 回复"}]
    assert [event.event_name for event in events] == ["message.start", "content.delta", "message.end"]
    assert events[0].message_id == assistant.id
    assert events[-1].message_id == assistant.id
    assert events[-1].payload["stop_reason"] == "complete"


def test_agent_runtime_v2_plan_request_preloads_existing_plan_card(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_v2_session_local(monkeypatch, SessionLocal)
    thread_id, user_message_id = _create_home_user_turn(SessionLocal, text="看下我的学习计划")
    plan_card = {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": "plan_card",
        "card_version": "1.0",
        "state": "active",
        "payload": {"scope": "week", "rationale": "测试计划", "tasks": []},
        "actions": [],
        "meta": {"source": "system"},
    }

    class FakeGraph:
        def invoke(self, state):
            assert state["route_kind"] == "generate_card"
            assert state["route"]["route_kind"] == "generate_card"
            assert state["target_card_type"] == "plan_card"
            assert state["card"] == plan_card
            from app.orchestrator.nodes.guard import guard_node
            from app.orchestrator.nodes.persist import persist_node

            guarded = guard_node(state)
            return {**guarded, **persist_node(guarded)}

    monkeypatch.setattr(agent_runtime_service, "load_latest_plan_card", lambda db, *, user_id: plan_card)
    monkeypatch.setattr(agent_runtime_service, "build_agent_graph", lambda: FakeGraph())

    asyncio.run(
        agent_runtime_service.run_agent_runtime_v2_turn(
            thread_id=thread_id,
            user_id=42,
            user_message_id=user_message_id,
        )
    )

    with SessionLocal() as db:
        assistant = db.scalar(select(Message).where(Message.thread_id == UUID(thread_id), Message.role == "assistant"))
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()

    assert assistant is not None
    assert assistant.content == [plan_card]
    assert [event.event_name for event in events] == ["message.start", "content.delta", "message.end"]


def test_agent_runtime_v2_defer_branch_finalizes_placeholder(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_v2_session_local(monkeypatch, SessionLocal)
    thread_id, user_message_id = _create_home_user_turn(SessionLocal)

    class FakeGraph:
        def invoke(self, state):
            return {**state, "route_kind": "defer", "deferred": True, "deferred_reason": "conversation:wait_current_card"}

    monkeypatch.setattr(agent_runtime_service, "build_agent_graph", lambda: FakeGraph())

    asyncio.run(
        agent_runtime_service.run_agent_runtime_v2_turn(
            thread_id=thread_id,
            user_id=42,
            user_message_id=user_message_id,
        )
    )

    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()

    assert [event.event_name for event in events] == ["message.start", "message.end"]
    assert events[-1].payload["stop_reason"] == "deferred"


def test_agent_runtime_v2_immersion_branch_finalizes_placeholder(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_v2_session_local(monkeypatch, SessionLocal)
    thread_id, user_message_id = _create_home_user_turn(SessionLocal)

    class FakeGraph:
        def invoke(self, state):
            return {
                **state,
                "deferred": True,
                "deferred_reason": "immersion_lock:user_message",
                "immersion_lock": {"card_id": "question-card-1"},
            }

    monkeypatch.setattr(agent_runtime_service, "build_agent_graph", lambda: FakeGraph())

    asyncio.run(
        agent_runtime_service.run_agent_runtime_v2_turn(
            thread_id=thread_id,
            user_id=42,
            user_message_id=user_message_id,
        )
    )

    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()

    assert [event.event_name for event in events] == ["message.start", "message.end"]
    assert events[-1].payload["stop_reason"] == "blocked"


def test_agent_runtime_v2_graph_error_finalizes_placeholder(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _patch_v2_session_local(monkeypatch, SessionLocal)
    thread_id, user_message_id = _create_home_user_turn(SessionLocal)

    class FakeGraph:
        def invoke(self, _state):
            raise RuntimeError("graph exploded")

    monkeypatch.setattr(agent_runtime_service, "build_agent_graph", lambda: FakeGraph())

    asyncio.run(
        agent_runtime_service.run_agent_runtime_v2_turn(
            thread_id=thread_id,
            user_id=42,
            user_message_id=user_message_id,
        )
    )

    with SessionLocal() as db:
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()

    assert [event.event_name for event in events] == ["message.start", "message.end"]
    assert events[-1].payload["stop_reason"] == "error"


def test_ask_agent_creates_and_reuses_inline_thread_with_snapshot(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    card_id, parent_thread_id = _create_parent_card(SessionLocal)

    first = _ask_agent(app_client, card_id=card_id)
    second = _ask_agent(app_client, card_id=card_id)

    assert first.status_code == 200
    assert second.status_code == 200
    first_thread_id = first.json()["result"]["thread_id"]
    assert second.json()["result"]["thread_id"] == first_thread_id

    with SessionLocal() as db:
        inline_threads = db.scalars(select(Thread).where(Thread.kind == "inline")).all()
        system_message = db.scalar(select(Message).where(Message.thread_id == UUID(first_thread_id), Message.role == "system"))

    assert len(inline_threads) == 1
    assert str(inline_threads[0].parent_thread_id) == parent_thread_id
    snapshot = system_message.meta["context_snapshot"]
    assert snapshot["card_id"] == card_id
    assert snapshot["source"] == "practice"
    assert snapshot["question_uid"] == "practice-inline-q1"


def test_ask_agent_creates_distinct_inline_threads_for_distinct_cards(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    card_one = _submitted_question_card(card_id=str(uuid4()))
    card_two = _submitted_question_card(card_id=str(uuid4()))
    _create_parent_with_cards(SessionLocal, cards=[card_one, card_two])

    first_thread_id = _ask_agent(app_client, card_id=card_one["card_id"]).json()["result"]["thread_id"]
    second_thread_id = _ask_agent(app_client, card_id=card_two["card_id"]).json()["result"]["thread_id"]

    assert first_thread_id != second_thread_id
    with SessionLocal() as db:
        inline_threads = db.scalars(select(Thread).where(Thread.kind == "inline")).all()
        snapshots = [
            db.scalar(select(Message).where(Message.thread_id == thread.id, Message.role == "system")).meta["context_snapshot"]
            for thread in inline_threads
        ]

    assert len(inline_threads) == 2
    assert {snapshot["card_id"] for snapshot in snapshots} == {card_one["card_id"], card_two["card_id"]}


def test_post_inline_message_streams_and_persists_assistant_activity(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _run_background_inline(monkeypatch, SessionLocal)
    card_id, _parent_thread_id = _create_parent_card(SessionLocal)
    inline_thread_id = _ask_agent(app_client, card_id=card_id).json()["result"]["thread_id"]

    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "为什么选 A？"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )

    assert response.status_code == 200
    with SessionLocal() as db:
        messages = db.scalars(select(Message).where(Message.thread_id == UUID(inline_thread_id))).all()
        events = db.scalars(
            select(ThreadEvent).where(ThreadEvent.thread_id == UUID(inline_thread_id)).order_by(ThreadEvent.seq.asc())
        ).all()
        activity = db.scalar(select(LearningActivity).where(LearningActivity.type == "concept_explained"))

    roles = {message.role for message in messages}
    assert roles == {"system", "user", "assistant"}
    assistant = next(message for message in messages if message.role == "assistant")
    user_message = next(message for message in messages if message.role == "user")
    assert assistant.content == [{"type": "text", "text": "单链表插入要先定位前驱。"}]
    assert assistant.meta["prompt_version"] == "1.1"
    assert assistant.meta["model"] == llm_task_model(AGENT_DEFAULT_TASK)
    assert assistant.meta["context_snapshot_ref"] == str(user_message.id)
    assert assistant.meta["token_usage"] == {"prompt": 3, "completion": 4}
    assert "latency_ms" in assistant.meta
    assert [event.event_name for event in events[:3]] == [
        "message.start",
        "content.delta",
        "message.end",
    ]
    assistant_events = events[3:]
    assistant_delta_types = [
        event.payload.get("type")
        for event in assistant_events
        if event.event_name == "content.delta"
    ]
    assert assistant_events[0].event_name == "message.start"
    assert assistant_delta_types[0] == "text"
    assert assistant_delta_types[-1] == "followup_actions"
    assert events[-1].event_name == "message.end"
    assert events[-1].payload["stop_reason"] == "complete"
    assert activity.ref_type == "concept_explanation"
    assert activity.ref_id == str(assistant.id)


def test_inline_user_context_snapshot_is_written_once_then_referenced(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _run_background_inline(monkeypatch, SessionLocal)
    card_id, _parent_thread_id = _create_parent_card(SessionLocal)
    inline_thread_id = _ask_agent(app_client, card_id=card_id).json()["result"]["thread_id"]

    for text in ("第一轮", "第二轮"):
        response = app_client.post(
            f"/api/v1/threads/{inline_thread_id}/messages",
            json={
                "role": "user",
                "content": [{"type": "text", "text": text}],
                "idempotency_key": str(uuid4()),
            },
            headers=auth_headers(),
        )
        assert response.status_code == 200

    with SessionLocal() as db:
        system_message = db.scalar(select(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "system"))
        user_starts = db.scalars(
            select(ThreadEvent)
            .where(ThreadEvent.thread_id == UUID(inline_thread_id), ThreadEvent.event_name == "message.start")
            .order_by(ThreadEvent.seq.asc())
        ).all()
        user_start_payloads = [event.payload for event in user_starts if event.payload.get("role") == "user"]
        users = [
            db.scalar(select(Message).where(Message.id == UUID(payload["message_id"])))
            for payload in user_start_payloads
        ]

    assert users[0].meta["context_snapshot"]["card_id"] == card_id
    assert "context_snapshot" not in users[1].meta
    assert users[1].meta == {"context_snapshot_ref": str(system_message.id)}
    assert user_start_payloads[0]["meta"]["context_snapshot"]["card_id"] == card_id
    assert user_start_payloads[1]["meta"] == {"context_snapshot_ref": str(system_message.id)}


def test_inline_stream_replays_events_after_last_event_id(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _run_background_inline(monkeypatch, SessionLocal)
    card_id, _parent_thread_id = _create_parent_card(SessionLocal)
    inline_thread_id = _ask_agent(app_client, card_id=card_id).json()["result"]["thread_id"]
    post_response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "为什么？"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )
    assert post_response.status_code == 200

    response = app_client.get(
        f"/api/v1/threads/{inline_thread_id}/stream",
        headers={**auth_headers(), "Last-Event-ID": "3"},
    )

    assert response.status_code == 200
    replayed = _read_sse_events(response)
    assert replayed[0]["id"] == "4"
    assert replayed[0]["event"] == "message.start"
    assert replayed[-1]["event"] == "message.end"
    replayed_deltas = [event for event in replayed if event["event"] == "content.delta"]
    assert '"type":"text"' in replayed_deltas[0]["data"]
    assert '"type":"followup_actions"' in replayed_deltas[-1]["data"]


def test_inline_prompt_history_uses_turn_window(monkeypatch) -> None:
    monkeypatch.setattr(settings, "inline_max_turns_window", 2)
    snapshot = {
        "source": "practice",
        "question_uid": "q-window",
        "section": "DS",
        "stem": "题干",
        "options": [],
        "correct_answer": "A",
        "user_answer": "A",
        "is_correct": True,
        "point_ids": [],
        "analysis": "解析",
    }
    history = []
    for index in range(1, 6):
        history.append(Message(role="user", content=[{"type": "text", "text": f"用户第 {index} 轮"}], meta={}))
        history.append(Message(role="assistant", content=[{"type": "text", "text": f"回答第 {index} 轮"}], meta={}))

    prompt_messages = inline_service.build_prompt_messages(context_snapshot=snapshot, history=history)

    assert [message["role"] for message in prompt_messages] == ["system", "user", "assistant", "user", "assistant"]
    assert [message["content"] for message in prompt_messages[1:]] == [
        "用户第 4 轮",
        "回答第 4 轮",
        "用户第 5 轮",
        "回答第 5 轮",
    ]


def test_inline_message_idempotency_and_pending_turn_guard(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    patch_inline_session_local(monkeypatch, SessionLocal)
    monkeypatch.setattr(background_tasks, "submit", lambda _factory: None)
    card_id, _parent_thread_id = _create_parent_card(SessionLocal)
    inline_thread_id = _ask_agent(app_client, card_id=card_id).json()["result"]["thread_id"]
    key = str(uuid4())
    payload = {
        "role": "user",
        "content": [{"type": "text", "text": "先问一轮"}],
        "idempotency_key": key,
    }

    first = app_client.post(f"/api/v1/threads/{inline_thread_id}/messages", json=payload, headers=auth_headers())
    second = app_client.post(f"/api/v1/threads/{inline_thread_id}/messages", json=payload, headers=auth_headers())
    conflict = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "第二轮"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json() == first.json()
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "inline_turn_in_progress"
    with SessionLocal() as db:
        user_count = db.scalar(
            select(func.count()).select_from(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "user")
        )
    assert user_count == 1


def test_force_inline_stream_error_preserves_partial_text_without_activity(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    _run_background_inline(monkeypatch, SessionLocal)
    monkeypatch.setattr(settings, "agent_force_inline_stream_error", True)
    card_id, _parent_thread_id = _create_parent_card(SessionLocal)
    inline_thread_id = _ask_agent(app_client, card_id=card_id).json()["result"]["thread_id"]

    response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "模拟错误"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers(),
    )

    assert response.status_code == 200
    with SessionLocal() as db:
        assistant = db.scalar(
            select(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "assistant")
        )
        error_event = db.scalar(select(ThreadEvent).where(ThreadEvent.thread_id == UUID(inline_thread_id), ThreadEvent.event_name == "error"))
        activity_count = db.scalar(select(func.count()).select_from(LearningActivity).where(LearningActivity.type == "concept_explained"))

    assert assistant.content == [{"type": "text", "text": FORCED_INLINE_ERROR_PARTIAL_TEXT}]
    assert error_event.payload["code"] == "forced_inline_stream_error"
    assert activity_count == 0


def test_review_context_snapshot_and_cross_user_post_guard(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    card_id, _parent_thread_id = _create_parent_card(SessionLocal, kind="review", source="review")
    inline_thread_id = _ask_agent(app_client, card_id=card_id).json()["result"]["thread_id"]

    other_user_response = app_client.post(
        f"/api/v1/threads/{inline_thread_id}/messages",
        json={
            "role": "user",
            "content": [{"type": "text", "text": "越权访问"}],
            "idempotency_key": str(uuid4()),
        },
        headers=auth_headers("other_user"),
    )

    assert other_user_response.status_code == 404
    assert other_user_response.json()["detail"]["code"] == "thread_not_found"
    with SessionLocal() as db:
        system_message = db.scalar(select(Message).where(Message.thread_id == UUID(inline_thread_id), Message.role == "system"))

    snapshot = system_message.meta["context_snapshot"]
    assert snapshot["source"] == "review"
    assert snapshot["wrong_book_item_id"]
    assert snapshot["review_count"] == 2
    assert snapshot["consecutive_correct"] == 1
    assert snapshot["previous_answer_snapshot"]["selected"] == "B"
