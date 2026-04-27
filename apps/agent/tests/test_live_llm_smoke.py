from __future__ import annotations

import os
from datetime import date

import pytest

from app.core.config import settings
from app.models import DailyRetrospective
from app.orchestrator.nodes.conversation import converse_with_llm
from app.orchestrator.nodes.router import RouterDecision, route_with_llm
from app.services import deepseek
from app.services.retrospective_service import RetrospectiveSummaryPayload, _build_summary_messages


pytestmark = pytest.mark.live_llm

LIVE_LLM_TIMEOUT_SECONDS = 20


def _require_live_llm() -> None:
    if os.environ.get("RUN_LIVE_LLM") != "1":
        pytest.skip("set RUN_LIVE_LLM=1 to run live LLM smoke tests")
    if not settings.deepseek_api_key.strip():
        pytest.skip("DEEPSEEK_API_KEY is required for live LLM smoke tests")


@pytest.mark.asyncio
async def test_live_router_tool_smoke(monkeypatch) -> None:
    _require_live_llm()
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)

    decision = await route_with_llm(
        {
            "user_id": 42,
            "thread_id": "live-router-smoke",
            "input_text": "今天不想写题",
            "event": {},
            "current_card": {},
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert isinstance(decision, RouterDecision)
    assert decision.route_kind == "chat"


@pytest.mark.asyncio
async def test_live_conversation_tool_smoke(monkeypatch) -> None:
    _require_live_llm()
    monkeypatch.setattr(settings, "llm_plan_timeout_seconds", LIVE_LLM_TIMEOUT_SECONDS)

    update = await converse_with_llm(
        {
            "user_id": 42,
            "thread_id": "live-conversation-smoke",
            "route_kind": "chat",
            "input_text": "今天不想写题",
            "event": {},
            "current_card": {},
            "user_context": {"user_profile": {"coach_persona": "balanced"}},
        }
    )

    assert update["route_kind"] == "push_chat_message"
    assert update["conversation_tool"] == "push_chat_message"
    assert 1 <= len(update["chat_message"].strip()) <= 1600


@pytest.mark.asyncio
async def test_live_retrospective_json_smoke() -> None:
    _require_live_llm()
    row = DailyRetrospective(
        user_id=42,
        local_date=date(2026, 4, 22),
        status="pending",
        total_minutes=45,
        activity_count=2,
        plan_completion_rate=0.5,
        evidence_json={
            "practice": {"session_count": 1, "correct": 5, "total": 10, "duration_ms": 1800000},
            "review": {"session_count": 0, "correct": 0, "total": 0, "mastered_added": 0, "duration_ms": 0},
            "concept_explained": {"turn_count": 1, "duration_ms": 900000},
            "diagnostic": {"completed": False, "count": 0},
            "self_assessment": {"submitted": False, "count": 0},
            "plan_adoption": {"count": 0},
        },
        alignment_breakdown_json={"aligned_pct": 0.8, "ad_hoc_pct": 0.2, "deviation_point_ids": []},
        mastery_delta_json={"top_improved": [], "top_dropped": []},
        wrong_book_delta_json={"added_count": 5, "point_ids": ["408-DS-PHASE2H"]},
        streak_snapshot_json={"current_streak_days": 2, "longest_streak_days": 3},
        plan_tasks_snapshot_json=[
            {"title": "线性表 10 题练习", "task_type": "practice", "status": "done"},
            {"title": "操作系统复习", "task_type": "review", "status": "pending"},
        ],
        user_reflection_text="今天练习正确率一般，明天想先复盘错题。",
    )

    raw = await deepseek.request_json_completion(
        messages=_build_summary_messages(row),
        timeout_seconds=LIVE_LLM_TIMEOUT_SECONDS,
        temperature=0.2,
        max_retries=0,
    )
    parsed = RetrospectiveSummaryPayload.model_validate(raw)

    assert str(parsed.affirmation or "").strip()
    assert str(parsed.issue or "").strip()
    assert str(parsed.suggestion or "").strip()
    assert len(parsed.next_day_suggestions) <= 3
