from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.core.config import settings
from app.services.deepseek import ToolCall
from app.services.plan import generate_plan_preview
from app.services.plan.llm import PLAN_TOOL_NAME


_POINT_IDS_BY_SECTION = {
    "DS": "ds.linear.array",
    "CO": "co.number.representation",
    "OS": "os.process.state",
    "CN": "cn.arch.layering",
}


@pytest.mark.asyncio
async def test_generate_plan_preview_uses_natural_week_window(monkeypatch) -> None:
    captured = []

    async def _fake_request_tool_completion(**kwargs):
        captured.append(kwargs)
        return ToolCall(name=PLAN_TOOL_NAME, arguments=_plan_arguments(date(2026, 4, 20), include_review=True))

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr("app.services.plan.llm._load_plan_context_sync", lambda **_kwargs: _context(is_first_plan=False))
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_request_tool_completion)

    outcome = await generate_plan_preview(user_id=42, diagnostic_test_id=None, valid_from=date(2026, 4, 22))

    assert outcome.status == "succeeded"
    assert outcome.request_json["valid_from"] == "2026-04-20"
    assert outcome.request_json["valid_to"] == "2026-04-26"
    assert outcome.request_json["dynamic_min_tasks"] == 7
    assert outcome.request_json["context"]["plan_rules"]["learning_mode"] == "sequential"


@pytest.mark.asyncio
async def test_generate_plan_preview_short_week_repairs_dynamic_min_tasks(monkeypatch) -> None:
    calls = []

    async def _fake_request_tool_completion(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return ToolCall(
                name=PLAN_TOOL_NAME,
                arguments=_plan_arguments(date(2026, 4, 22), count=4, include_review=True),
            )
        return ToolCall(
            name=PLAN_TOOL_NAME,
            arguments=_plan_arguments(date(2026, 4, 22), count=5, include_review=False),
        )

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr("app.services.plan.llm._load_plan_context_sync", lambda **_kwargs: _context(is_first_plan=True))
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_request_tool_completion)

    outcome = await generate_plan_preview(user_id=42, diagnostic_test_id=None, valid_from=date(2026, 4, 22))

    assert outcome.status == "succeeded"
    assert len(calls) == 2
    assert outcome.request_json["valid_from"] == "2026-04-22"
    assert outcome.request_json["dynamic_min_tasks"] == 5
    assert outcome.response_json["repaired"] is True


@pytest.mark.asyncio
async def test_generate_plan_preview_skips_current_week_when_first_week_too_short(monkeypatch) -> None:
    async def _fake_request_tool_completion(**_kwargs):
        return ToolCall(name=PLAN_TOOL_NAME, arguments=_plan_arguments(date(2026, 4, 27), include_review=False))

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr("app.services.plan.llm._load_plan_context_sync", lambda **_kwargs: _context(is_first_plan=True))
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_request_tool_completion)

    outcome = await generate_plan_preview(user_id=42, diagnostic_test_id=None, valid_from=date(2026, 4, 24))

    assert outcome.status == "succeeded"
    assert outcome.request_json["valid_from"] == "2026-04-27"
    assert outcome.request_json["valid_to"] == "2026-05-03"
    assert outcome.request_json["skipped_current_week"] is True


@pytest.mark.asyncio
async def test_generate_plan_preview_cold_start_rejects_review(monkeypatch) -> None:
    calls = []

    async def _fake_request_tool_completion(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return ToolCall(name=PLAN_TOOL_NAME, arguments=_plan_arguments(date(2026, 4, 20), include_review=True))
        return ToolCall(name=PLAN_TOOL_NAME, arguments=_plan_arguments(date(2026, 4, 20), include_review=False))

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(
        "app.services.plan.llm._load_plan_context_sync",
        lambda **_kwargs: _context(is_first_plan=True, exam_year=2030),
    )
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_request_tool_completion)

    outcome = await generate_plan_preview(user_id=42, diagnostic_test_id=None, valid_from=date(2026, 4, 20))

    assert outcome.status == "succeeded"
    assert len(calls) == 2
    assert outcome.request_json["context"]["plan_rules"]["phase"] == "foundation"
    assert outcome.request_json["context"]["plan_rules"]["is_cold_start"] is True


@pytest.mark.asyncio
async def test_generate_plan_preview_sequential_primary_subject_rules(monkeypatch) -> None:
    async def _fake_request_tool_completion(**_kwargs):
        return ToolCall(name=PLAN_TOOL_NAME, arguments=_plan_arguments(date(2026, 4, 20), include_review=True))

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(
        "app.services.plan.llm._load_plan_context_sync",
        lambda **_kwargs: _context(is_first_plan=False, learning_mode="sequential", primary_subject="DS"),
    )
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", _fake_request_tool_completion)

    outcome = await generate_plan_preview(user_id=42, diagnostic_test_id=None, valid_from=date(2026, 4, 20))

    assert outcome.status == "succeeded"
    rules = outcome.request_json["context"]["plan_rules"]
    assert rules["learning_mode"] == "sequential"
    assert rules["primary_subject"] == "DS"


def _context(
    *,
    is_first_plan: bool,
    exam_year: int | None = 2026,
    learning_mode: str | None = None,
    primary_subject: str | None = None,
) -> dict:
    return {
        "plan_signal_level": "low",
        "defaults": {
            "exam_code": "408",
            "target_exam_date": "2026-12-19",
            "daily_minutes_weekday": 240,
            "daily_minutes_weekend": 360,
            "phase": "foundation",
        },
        "profile": {
            "daily_minutes_weekday": 240,
            "daily_minutes_weekend": 360,
            "learning_mode": learning_mode,
            "primary_subject": primary_subject,
            "exam_year": exam_year,
            "is_autopilot": False,
        },
        "is_first_plan": is_first_plan,
        "self_assessment": [],
        "diagnostic": {},
        "mastery": [],
    }


def _plan_arguments(start: date, *, count: int = 7, include_review: bool) -> dict:
    sections = ["DS", "CO", "OS", "CN"]
    tasks = []
    for index in range(count):
        task_type = "review" if include_review and index == count - 1 else "lecture"
        section = sections[index % len(sections)]
        tasks.append(
            {
                "date": (start + timedelta(days=index)).isoformat(),
                "section": section,
                "task_type": task_type,
                "exam_code": "408",
                "mock_exam_year": None,
                "title": f"{section} {task_type} {index + 1}",
                "estimated_minutes": 60,
                "point_ids": [_POINT_IDS_BY_SECTION[section]],
                "narrative": "完成本周计划任务。",
            }
        )
    return {"rationale": "本周计划已按规则生成。", "tasks": tasks}
