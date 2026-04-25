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
from datetime import date, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select

from app.models import Message, StudyPlan, ThreadEvent
from app.services import background_tasks
from app.services.onboarding_dialog_service import ONBOARDING_CHIP_SETS
from tests.helpers import auth_headers, create_home_thread, patch_inline_session_local


def test_chip_sets_remain_available() -> None:
    """精简后仍要保留 thread_service 引用的 level_subjects + skip_or_diag。"""
    assert "level_subjects" in ONBOARDING_CHIP_SETS
    assert "skip_or_diag" in ONBOARDING_CHIP_SETS
    assert ONBOARDING_CHIP_SETS["skip_or_diag"][0]["description"]


def test_routing_picks_onboarding_runner_for_self_assessment_stage(app_client, sqlite_engine, monkeypatch) -> None:
    onboarding_calls = []
    orchestrator_calls = []

    async def fake_onboarding(**kwargs):
        onboarding_calls.append(kwargs)

    async def fake_orchestrator(**kwargs):
        orchestrator_calls.append(kwargs)

    monkeypatch.setattr("app.api.v1.threads.run_onboarding_turn", fake_onboarding)
    monkeypatch.setattr("app.api.v1.threads.run_orchestrated_turn", fake_orchestrator)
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


def test_runtime_v2_flag_routes_home_messages_to_langgraph(app_client, monkeypatch) -> None:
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
