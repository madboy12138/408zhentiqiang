from __future__ import annotations

import json
import sys
from datetime import date, timedelta

import pytest

from app.services.deepseek import ToolCall
from scripts import onboarding_batch_probe as probe


_POINT_IDS_BY_SECTION = {
    "DS": "ds.linear.array",
    "CO": "co.number.representation",
    "OS": "os.process.state",
    "CN": "cn.arch.layering",
}


def test_generate_cases_is_reproducible_and_scaled() -> None:
    first = probe.generate_cases(count=30, seed=408)
    second = probe.generate_cases(count=30, seed=408)

    assert [case.to_dict() for case in first] == [case.to_dict() for case in second]
    assert len(first) == 30
    assert {case.category for case in first} == {"normal", "fuzzy", "correction", "detour"}
    assert all(case.turns for case in first)


def test_redact_secrets_masks_openrouter_key_shape() -> None:
    payload = {
        "key": "sk-or-v1-abcdefghijklmnopqrstuvwxyz123456",
        "nested": ["prefix sk-abcdefghijklmnopqrstuvwxyz suffix"],
    }

    redacted = probe.redact_secrets(payload)

    assert redacted["key"] == "<redacted_api_key>"
    assert redacted["nested"] == ["prefix <redacted_api_key> suffix"]


def test_configure_openrouter_requires_env_key(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("LLM_AGENT_DEFAULT_API_KEY", raising=False)
    config = probe.BatchConfig(
        case_count=1,
        seed=408,
        model=probe.DEFAULT_MODEL,
        base_url=probe.DEFAULT_BASE_URL,
        output_dir=tmp_path,
        db_path=tmp_path / "batch.sqlite",
        keep_db=False,
        skip_preflight=True,
        preflight_only=False,
        onboarding_timeout_seconds=25,
        plan_timeout_seconds=90,
    )

    with pytest.raises(RuntimeError, match="LLM_AGENT_DEFAULT_API_KEY"):
        probe.configure_openrouter(config)


@pytest.mark.asyncio
async def test_run_case_with_fake_llm_creates_plan_card(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    probe.patch_session_factory(SessionLocal)

    async def fake_chat_completion_json(*, messages, **_kwargs):
        payload = json.loads(messages[-1]["content"])
        print("fake_chat_completion_json", sorted(payload.keys()), flush=True)
        if "gap_hint" in payload:
            return {
                "reply": "好的，正在为你生成计划。",
                "signals": {"mentioned": [], "implied": [], "stated": []},
            }
        if "signals" in payload:
            return {
                "candidate_slots": [
                    {"field": "sections.DS", "value": "basic", "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                    {"field": "sections.CO", "value": "basic", "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                    {"field": "sections.OS", "value": "basic", "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                    {"field": "sections.CN", "value": "basic", "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                    {"field": "daily_minutes_weekday", "value": 90, "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                    {"field": "daily_minutes_weekend", "value": 180, "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                    {"field": "learning_mode", "value": "sequential", "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                    {"field": "primary_subject", "value": "DS", "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                    {"field": "exam_year", "value": 2027, "confidence": "high", "evidence": case.turns[0], "commit_policy": "commit_now"},
                ]
            }
        return {"reply": "好的，正在为你生成计划。"}

    async def fake_request_tool_completion(*, messages, tools=None, **_kwargs):
        payload = json.loads(messages[-1]["content"])
        tool_names = {
            tool["function"]["name"]
            for tool in (tools or [])
            if isinstance(tool, dict) and isinstance(tool.get("function"), dict)
        }
        print("fake_request_tool_completion", sorted(tool_names), sorted(payload.keys()), flush=True)
        if "submit_long_term_outline" in tool_names or "phase_windows" in payload:
            return ToolCall(
                name="submit_long_term_outline",
                arguments={
                    "rationale": "先补四科基础，再用真题强化，最后以模考和错题复盘收束。",
                    "phases": [
                        {
                            **window,
                            "primary_subjects": ["DS", "CO"] if window["phase_id"] == "foundation" else ["OS", "CN", "DS"],
                            "goals": ["完成高频点首轮", "建立知识框架", "形成复盘节奏"],
                            "key_milestones": ["阶段目标验收"],
                        }
                        for window in payload["phase_windows"]
                    ],
                },
            )
        valid_from = date.fromisoformat(payload["valid_from"])
        sections = ["DS", "CO", "OS", "CN", "DS", "CO", "OS"]
        tasks = []
        for index, section in enumerate(sections):
            tasks.append(
                {
                    "date": (valid_from + timedelta(days=index)).isoformat(),
                    "section": section,
                    "task_type": "lecture" if index % 2 == 0 else "practice",
                    "exam_code": "408",
                    "mock_exam_year": None,
                    "title": f"{section} 基础任务 {index + 1}",
                    "estimated_minutes": 60,
                    "point_ids": [_POINT_IDS_BY_SECTION[section]],
                    "narrative": "补基础并做少量练习。",
                }
            )
        return ToolCall(name="submit_plan", arguments={"rationale": "先补基础。", "tasks": tasks})

    monkeypatch.setattr("app.services.deepseek.chat_completion_json", fake_chat_completion_json)
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", fake_request_tool_completion)
    import app.services.plan.llm as debug_plan_llm
    print("patched request_tool_completion", debug_plan_llm.request_tool_completion, flush=True)

    case = probe.OnboardingCase(
        case_id="normal_fake",
        category="normal",
        persona={},
        turns=[
            "我 2027 年考 408，四门基础一般，工作日 90 分钟，周末 3 小时，"
            "一门一门攻，直接生成计划。"
        ],
    )

    def trace_calls(frame, event, arg):
        if event == "call" and (
            frame.f_code.co_filename.endswith("services/onboarding/runner.py")
            or frame.f_code.co_filename.endswith("scripts/onboarding_batch_probe.py")
            or frame.f_code.co_filename.endswith("services/onboarding/guard.py")
            or frame.f_code.co_filename.endswith("services/plan/orchestrator.py")
            or frame.f_code.co_filename.endswith("services/plan/llm.py")
        ):
            print("TRACE", frame.f_code.co_filename.rsplit("/", 3)[-1], frame.f_code.co_name, frame.f_lineno, flush=True)
        return trace_calls

    sys.settrace(trace_calls)
    try:
        result = await probe.run_case(case, SessionLocal=SessionLocal, user_id=42)
    finally:
        sys.settrace(None)

    assert result.status == "passed"
    assert result.final["plan_generation"]["status"] == "succeeded"
    assert result.final["plan_card"]["state"] == "active"
    assert result.final["study_plan"]["task_count"] == 7
