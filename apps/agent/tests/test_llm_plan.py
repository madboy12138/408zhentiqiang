from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.core.config import settings
from app.services.deepseek import ToolCall
from app.services.plan import GeneratedPlanTask, generate_plan_preview
from app.services.plan.llm import PLAN_TOOL_NAME


@pytest.mark.asyncio
async def test_llm_plan_degrades_when_api_key_is_empty(monkeypatch) -> None:
    monkeypatch.setattr(settings, "deepseek_api_key", "")
    monkeypatch.setattr("app.services.plan.llm._load_plan_context_sync", lambda **_kwargs: {})

    outcome = await generate_plan_preview(
        user_id=42,
        diagnostic_test_id="00000000-0000-0000-0000-000000000001",
        valid_from=date(2026, 4, 20),
    )

    assert outcome.status == "failed"
    assert outcome.error_code == "missing_api_key"
    assert outcome.tasks == []


@pytest.mark.asyncio
async def test_llm_plan_repairs_first_validation_error(monkeypatch) -> None:
    calls = []

    async def _fake_request_tool_completion(**_kwargs):
        calls.append(_kwargs)
        if len(calls) == 1:
            return ToolCall(name=PLAN_TOOL_NAME, arguments={"rationale": "计划太短", "tasks": []})
        return ToolCall(name=PLAN_TOOL_NAME, arguments=_valid_plan_arguments())

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr("app.services.plan.llm._load_plan_context_sync", lambda **_kwargs: {})
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_request_tool_completion)

    outcome = await generate_plan_preview(
        user_id=42,
        diagnostic_test_id="00000000-0000-0000-0000-000000000001",
        valid_from=date(2026, 4, 20),
    )

    assert outcome.status == "succeeded"
    assert len(calls) == 2
    assert calls[0]["thinking"] == {"type": "enabled"}
    assert calls[0]["tool_choice"] == {"type": "function", "function": {"name": PLAN_TOOL_NAME}}
    assert outcome.response_json["repaired"] is True
    assert len(outcome.tasks) == 7


@pytest.mark.asyncio
async def test_llm_plan_omits_named_tool_choice_for_deepseek_reasoner(monkeypatch) -> None:
    calls = []

    async def _fake_request_tool_completion(**_kwargs):
        calls.append(_kwargs)
        return ToolCall(name=PLAN_TOOL_NAME, arguments=_valid_plan_arguments())

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(settings, "deepseek_generator_model", "deepseek-reasoner")
    monkeypatch.setattr("app.services.plan.llm._load_plan_context_sync", lambda **_kwargs: {})
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_request_tool_completion)

    outcome = await generate_plan_preview(
        user_id=42,
        diagnostic_test_id="00000000-0000-0000-0000-000000000001",
        valid_from=date(2026, 4, 20),
    )

    assert outcome.status == "succeeded"
    assert calls[0]["model"] == "deepseek-reasoner"
    assert calls[0]["tool_choice"] is None
    assert calls[0]["thinking"] == {"type": "enabled"}


@pytest.mark.asyncio
async def test_llm_plan_degrades_after_repair_validation_error(monkeypatch) -> None:
    async def _fake_request_tool_completion(**_kwargs):
        return ToolCall(name=PLAN_TOOL_NAME, arguments={"rationale": "计划太短", "tasks": []})

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr("app.services.plan.llm._load_plan_context_sync", lambda **_kwargs: {})
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_request_tool_completion)

    outcome = await generate_plan_preview(user_id=42, diagnostic_test_id="00000000-0000-0000-0000-000000000001")

    assert outcome.status == "failed"
    assert outcome.error_code == "plan_validation_failed"
    assert outcome.rationale == "计划暂未生成完整。可以稍后重新生成计划。"
    assert outcome.error_message == "计划生成结果未通过校验，请点击重新生成。"
    assert "GeneratedPlan" not in outcome.error_message
    assert outcome.tasks == []


def test_generated_plan_task_accepts_mock_exam_year() -> None:
    task = GeneratedPlanTask.model_validate(
        {
            "date": "2026-04-25",
            "section": "DS",
            "task_type": "mock_exam",
            "exam_code": "408",
            "mock_exam_year": 2025,
            "title": "2025 年整卷模考",
            "estimated_minutes": 180,
            "point_ids": [],
            "narrative": "完成 2025 年完整真题。",
        }
    )

    assert task.task_type == "mock_exam"
    assert task.exam_code == "408"
    assert task.mock_exam_year == 2025


def _valid_plan_arguments() -> dict:
    tasks = []
    sections = ["DS", "CO", "OS", "CN"]
    start = date(2026, 4, 20)
    for index in range(7):
        section = sections[index % len(sections)]
        tasks.append(
            {
                "date": (start + timedelta(days=index % 7)).isoformat(),
                "section": section,
                "task_type": "review" if index == 6 else "lecture",
                "exam_code": "408",
                "mock_exam_year": None,
                "title": f"{section} 任务 {index + 1}",
                "estimated_minutes": 60,
                "point_ids": [f"{section.lower()}.demo.point"],
                "narrative": "按计划学习并完成记录。",
            }
        )
    return {"rationale": "根据当前信息生成一版本周学习计划。", "tasks": tasks}
