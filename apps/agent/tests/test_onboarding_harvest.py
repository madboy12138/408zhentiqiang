from __future__ import annotations

import pytest

from app.core.config import AGENT_HARVEST_TASK
from app.services.deepseek import ToolCall
from app.services.onboarding.harvest import (
    call_harvest_llm,
    deterministic_profile_slots,
    deterministic_section_slots,
)
from app.services.onboarding.state import OnboardingState
from app.services.onboarding.time_context import build_time_context


@pytest.mark.asyncio
async def test_call_harvest_llm_uses_dedicated_harvest_task(monkeypatch) -> None:
    captured = {}

    async def fake_request_tool_completion(**kwargs):
        captured.update(kwargs)
        return ToolCall(
            name="record_onboarding_signals",
            arguments={"section_levels": [], "profile_facts": []},
        )

    monkeypatch.setattr(
        "app.services.deepseek.request_tool_completion",
        fake_request_tool_completion,
    )

    await call_harvest_llm(
        OnboardingState(),
        user_utterances=["工作日每天 3 小时，周末 6 小时。"],
        signals={"mentioned": [], "implied": [], "stated": []},
        time_context=build_time_context(),
    )

    assert captured["task"] == AGENT_HARVEST_TASK


@pytest.mark.asyncio
async def test_call_harvest_llm_includes_time_context(monkeypatch) -> None:
    captured = {}

    async def fake_request_tool_completion(**kwargs):
        captured.update(kwargs)
        return ToolCall(
            name="record_onboarding_signals",
            arguments={"section_levels": [], "profile_facts": []},
        )

    monkeypatch.setattr(
        "app.services.deepseek.request_tool_completion",
        fake_request_tool_completion,
    )
    time_context = {"today": "2026-04-27", "valid_exam_years": [2027, 2028]}

    await call_harvest_llm(
        OnboardingState(),
        user_utterances=["明年考试"],
        signals={"mentioned": [], "implied": [], "stated": []},
        time_context=time_context,
    )

    payload = captured["messages"][-1]["content"]
    assert '"time_context"' in payload
    assert '"today": "2026-04-27"' in payload


def test_deterministic_section_slots_keeps_all_scope_for_global_weakness() -> None:
    slots = deterministic_section_slots("我是跨考生，这四门科目都挺弱的。")

    assert {slot.field: slot.value for slot in slots} == {
        "sections.DS": "basic",
        "sections.CO": "basic",
        "sections.OS": "basic",
        "sections.CN": "basic",
    }


def test_deterministic_profile_slots_extract_mode_and_primary_subject() -> None:
    slots = deterministic_profile_slots("我比较配合，可以一门一门攻，先补操作系统。")

    assert {slot.field: slot.value for slot in slots} == {
        "learning_mode": "sequential",
    }


def test_deterministic_slots_carry_evidence_span() -> None:
    text = "我是跨考生，这四门科目都挺弱的。"
    slots = deterministic_section_slots(text)

    assert slots
    assert {slot.evidence_span for slot in slots} == {text}
