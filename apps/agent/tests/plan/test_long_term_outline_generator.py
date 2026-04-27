from __future__ import annotations

from datetime import date

import pytest

from app.services.plan.arc import get_exam_date
from app.services.plan.llm import (
    LONG_TERM_OUTLINE_TOOL_NAME,
    generate_long_term_outline_preview,
    _long_term_phase_windows,
)
from tests.fakes.scripted_llm import ScriptedLLM


@pytest.mark.asyncio
async def test_generate_long_term_outline_uses_tool_contract(monkeypatch) -> None:
    valid_from = date(2026, 4, 27)
    phase_windows = _long_term_phase_windows(valid_from=valid_from, exam_date=get_exam_date(2027))
    scripted = ScriptedLLM.from_steps(
        {
            "id": "long-term-outline",
            "method": "request_tool_completion",
            "expect": {
                "tool_choice": {"type": "function", "function": {"name": LONG_TERM_OUTLINE_TOOL_NAME}},
                "tools_include": LONG_TERM_OUTLINE_TOOL_NAME,
                "last_message_contains": '"exam_year": 2027',
            },
            "response": {
                "tool_call": {
                    "name": LONG_TERM_OUTLINE_TOOL_NAME,
                    "arguments": _outline_arguments(phase_windows),
                }
            },
        }
    )
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", scripted.request_tool_completion)

    outcome = await generate_long_term_outline_preview(
        user_id=42,
        request_context=_context(),
        valid_from=valid_from,
        exam_year=2027,
    )

    assert outcome.status == "succeeded"
    assert outcome.rationale
    assert len(outcome.phases) == 3
    assert [phase.phase_id for phase in outcome.phases] == ["foundation", "intensive", "sprint"]
    assert outcome.phases[0].start_date == valid_from
    assert outcome.phases[-1].end_date == get_exam_date(2027)
    assert all(left.end_date < right.start_date for left, right in zip(outcome.phases, outcome.phases[1:], strict=False))
    assert outcome.phases[0].primary_subjects[0] == "DS"
    assert all(subject in {"DS", "OS", "CN", "CO"} for phase in outcome.phases for subject in phase.primary_subjects)
    scripted.assert_all_used()


def _outline_arguments(phase_windows: list[dict]) -> dict:
    subjects = {
        "foundation": ["DS", "CO"],
        "intensive": ["OS", "CN", "DS"],
        "sprint": ["DS", "OS", "CN", "CO"],
    }
    goals = {
        "foundation": ["补齐数据结构基础", "建立组成原理框架", "完成高频点首轮"],
        "intensive": ["完成真题专题训练", "沉淀四科错因", "提升综合解题速度"],
        "sprint": ["稳定整卷节奏", "回炉高频错题", "固化考前模板"],
    }
    milestones = {
        "foundation": ["四科高频点首轮完成"],
        "intensive": ["近年真题专题过一轮"],
        "sprint": ["完成多次整卷模考"],
    }
    return {
        "rationale": "先按薄弱科补基础，再用真题专题强化，考前以模考和错题回炉稳定得分。",
        "phases": [
            {
                **window,
                "primary_subjects": subjects[window["phase_id"]],
                "goals": goals[window["phase_id"]],
                "key_milestones": milestones[window["phase_id"]],
            }
            for window in phase_windows
        ],
    }


def _context() -> dict:
    return {
        "profile": {
            "daily_minutes_weekday": 120,
            "daily_minutes_weekend": 240,
            "learning_mode": "sequential",
            "primary_subject": "DS",
            "exam_year": 2027,
        },
        "self_assessment": [
            {"section": "DS", "level": "basic", "notes": "链表和树薄弱"},
            {"section": "CO", "level": "intermediate", "notes": None},
            {"section": "OS", "level": "basic", "notes": "同步互斥薄弱"},
            {"section": "CN", "level": "advanced", "notes": None},
        ],
    }
