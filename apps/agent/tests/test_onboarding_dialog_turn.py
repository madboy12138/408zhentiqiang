"""B+ 重构后保留的 onboarding 集成测试。

旧的 normalize_* / prompt 拼装测试已经随 onboarding_dialog_service.py
精简而删除（详见 B_plus_design.md §11）。新核心逻辑测试在
test_onboarding_b_plus.py。

本文件聚焦：
- 路由：根据 onboarding stage 决定调 onboarding_turn / orchestrated_turn / runtime_v2
- 后台任务失败兜底（P0 死锁修复）
"""

from __future__ import annotations

import asyncio
import threading
from datetime import date, timedelta
from uuid import UUID, uuid4

import anyio.to_thread
import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

from app.api.v1 import cards, health, me, onboarding, scheduler, snippet, threads
from app.core.config import settings
from app.db.session import get_db
from app.models import Message, StudyPlan, ThreadEvent
from app.services import background_tasks
from app.services.onboarding_dialog_service import ONBOARDING_CHIP_SETS
from tests.helpers import auth_headers, create_home_thread, patch_inline_session_local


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


def test_chip_sets_remain_available() -> None:
    """精简后仍要保留 thread_service 引用的 level_subjects + skip_or_diag。"""
    assert "level_subjects" in ONBOARDING_CHIP_SETS
    assert "skip_or_diag" in ONBOARDING_CHIP_SETS
    assert ONBOARDING_CHIP_SETS["skip_or_diag"][0]["description"]


def test_routing_picks_onboarding_runner_for_self_assessment_stage(app_client, sqlite_engine, monkeypatch) -> None:
    onboarding_calls = []
    orchestrator_calls = []
    runtime_v2_calls = []

    async def fake_onboarding(**kwargs):
        onboarding_calls.append(kwargs)

    async def fake_orchestrator(**kwargs):
        orchestrator_calls.append(kwargs)

    async def fake_runtime_v2(**kwargs):
        runtime_v2_calls.append(kwargs)

    monkeypatch.setattr("app.core.config.settings.agent_runtime_v2_enabled", True)
    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", fake_onboarding)
    monkeypatch.setattr("app.api.v1.threads.run_orchestrated_turn", fake_orchestrator)
    monkeypatch.setattr("app.api.v1.threads.run_agent_runtime_v2_turn", fake_runtime_v2)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    thread = create_home_thread(app_client)

    response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "考研 408"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert len(onboarding_calls) == 1
    assert orchestrator_calls == []
    assert runtime_v2_calls == []


def test_routing_picks_orchestrator_when_onboarding_completed(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    today = date.today()
    with SessionLocal() as db:
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=today,
                valid_to=today + timedelta(days=6),
                is_active=True,
            )
        )
        db.commit()

    onboarding_calls = []
    orchestrator_calls = []

    async def fake_onboarding(**kwargs):
        onboarding_calls.append(kwargs)

    async def fake_orchestrator(**kwargs):
        orchestrator_calls.append(kwargs)

    monkeypatch.setattr("app.core.config.settings.agent_runtime_v2_enabled", False)
    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", fake_onboarding)
    monkeypatch.setattr("app.api.v1.threads.run_orchestrated_turn", fake_orchestrator)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    thread = create_home_thread(app_client)

    response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "今天学什么"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert onboarding_calls == []
    assert len(orchestrator_calls) == 1


def test_runtime_v2_default_routes_completed_home_messages_to_langgraph(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    today = date.today()
    with SessionLocal() as db:
        db.add(
            StudyPlan(
                user_id=42,
                valid_from=today,
                valid_to=today + timedelta(days=6),
                is_active=True,
            )
        )
        db.commit()

    onboarding_calls = []
    orchestrator_calls = []
    runtime_v2_calls = []

    async def fake_onboarding(**kwargs):
        onboarding_calls.append(kwargs)

    async def fake_orchestrator(**kwargs):
        orchestrator_calls.append(kwargs)

    async def fake_runtime_v2(**kwargs):
        runtime_v2_calls.append(kwargs)

    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", fake_onboarding)
    monkeypatch.setattr("app.api.v1.threads.run_orchestrated_turn", fake_orchestrator)
    monkeypatch.setattr("app.api.v1.threads.run_agent_runtime_v2_turn", fake_runtime_v2)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    thread = create_home_thread(app_client)

    response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "今天学什么"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert response.status_code == 200
    assert onboarding_calls == []
    assert orchestrator_calls == []
    assert len(runtime_v2_calls) == 1


def test_background_runner_failure_finalizes_turn_and_allows_next_message(app_client, sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    patch_inline_session_local(monkeypatch, SessionLocal)
    calls = []

    async def failing_onboarding(**kwargs):
        calls.append(kwargs)
        raise RuntimeError("runner exploded")

    monkeypatch.setattr("app.core.config.settings.agent_runtime_v2_enabled", False)
    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", failing_onboarding)
    monkeypatch.setattr(background_tasks, "submit", lambda coro_factory: asyncio.run(coro_factory()))
    thread = create_home_thread(app_client)

    first_response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "考研 408"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert first_response.status_code == 200
    thread_id = UUID(thread["id"])
    with SessionLocal() as db:
        assistant = db.scalars(
            select(Message)
            .where(Message.thread_id == thread_id, Message.role == "assistant")
            .order_by(Message.created_at.desc(), Message.id.desc())
        ).first()
        assert assistant is not None
        assert assistant.content == [{"type": "text", "text": "回复生成失败，请稍后重试。"}]
        assert assistant.meta["error"]["code"] == "background_task_failed"
        end_event = db.scalar(
            select(ThreadEvent).where(
                ThreadEvent.message_id == assistant.id,
                ThreadEvent.event_name == "message.end",
            )
        )
        assert end_event is not None
        assert end_event.payload["stop_reason"] == "background_error"

    second_response = app_client.post(
        f"/api/v1/threads/{thread['id']}/messages",
        json={"role": "user", "content": [{"type": "text", "text": "再试一次"}], "idempotency_key": str(uuid4())},
        headers=auth_headers(),
    )

    assert second_response.status_code == 200
    assert len(calls) == 2
