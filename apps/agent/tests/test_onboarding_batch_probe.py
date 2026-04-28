from __future__ import annotations

import json
from datetime import date, timedelta
from types import SimpleNamespace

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
    monkeypatch.setattr(
        probe,
        "llm_task_config",
        lambda _task: SimpleNamespace(api_key=""),
    )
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
@pytest.mark.integration
async def test_run_case_with_fake_llm_creates_plan_card(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    probe.patch_session_factory(SessionLocal)

    async def fake_onboarding_harvest_tool_completion(*, messages, tools=None, **_kwargs):
        tool_name = ""
        if tools and isinstance(tools, list):
            tool_name = (tools[0].get("function") or {}).get("name") or ""
        if tool_name == "decide_and_reply":
            return ToolCall(
                name="decide_and_reply",
                arguments={
                    "next_action": "generate_initial_plan",
                    "reply_text": "好的，正在为你生成计划。",
                    "user_intent": "ask_for_plan",
                },
            )
        evidence_span = case.turns[0]
        return ToolCall(
            name="record_onboarding_signals",
            arguments={
                "section_levels": [
                    {"section": "DS", "level": "basic", "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                    {"section": "CO", "level": "basic", "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                    {"section": "OS", "level": "basic", "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                    {"section": "CN", "level": "basic", "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                ],
                "profile_facts": [
                    {"field": "daily_minutes_weekday", "value": 90, "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                    {"field": "daily_minutes_weekend", "value": 180, "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                    {"field": "learning_mode", "value": "sequential", "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                    {"field": "primary_subject", "value": "DS", "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                    {"field": "exam_year", "value": 2027, "evidence_span": evidence_span, "commit_policy": "commit_now", "confidence": "high"},
                ],
            },
        )

    async def fake_request_tool_completion(*, messages, tools=None, **_kwargs):
        payload = json.loads(messages[-1]["content"])
        tool_names = {
            tool["function"]["name"]
            for tool in (tools or [])
            if isinstance(tool, dict) and isinstance(tool.get("function"), dict)
        }
        if "submit_long_term_outline" in tool_names:
            phase_windows = payload["phase_windows"]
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
                        for window in phase_windows
                    ],
                },
            )
        assert "submit_plan" in tool_names
        if "valid_from" in payload:
            valid_from = date.fromisoformat(payload["valid_from"])
            rules = payload.get("context", {}).get("plan_rules", {})
            include_review = not bool(rules.get("is_cold_start"))
            task_count = int(payload.get("dynamic_min_tasks") or rules.get("dynamic_min_tasks") or 7)
        else:
            invalid_tasks = (payload.get("invalid_plan") or {}).get("tasks") or []
            valid_from = date.fromisoformat(invalid_tasks[0]["date"])
            validation_text = json.dumps(payload.get("validation_error") or {}, ensure_ascii=False)
            include_review = "must include at least 1 review" in validation_text
            task_count = len(invalid_tasks) or 7
        sections = ["DS", "CO", "OS", "CN", "DS", "CO", "OS"][:task_count]
        tasks = []
        for index, section in enumerate(sections):
            task_type = (
                "review"
                if include_review and index == len(sections) - 1
                else ("lecture" if index % 2 == 0 else "practice")
            )
            tasks.append(
                {
                    "date": (valid_from + timedelta(days=index)).isoformat(),
                    "section": section,
                    "task_type": task_type,
                    "exam_code": "408",
                    "mock_exam_year": None,
                    "title": f"{section} 基础任务 {index + 1}",
                    "estimated_minutes": 60,
                    "point_ids": [_POINT_IDS_BY_SECTION[section]],
                    "narrative": "补基础并做少量练习。",
                }
            )
        return ToolCall(name="submit_plan", arguments={"rationale": "先补基础。", "tasks": tasks})

    monkeypatch.setattr("app.services.deepseek.request_tool_completion", fake_onboarding_harvest_tool_completion)
    monkeypatch.setattr("app.services.plan.llm.request_tool_completion", fake_request_tool_completion)

    case = probe.OnboardingCase(
        case_id="normal_fake",
        category="normal",
        persona={},
        turns=[
            "我 2027 年考 408，四门基础一般，工作日 90 分钟，周末 3 小时，"
            "一门一门攻，直接生成计划。"
        ],
    )
    result = await probe.run_case(case, SessionLocal=SessionLocal, user_id=42)

    assert result.status == "passed", result.to_dict()
    assert result.final["plan_generation"]["status"] == "succeeded"
    assert result.final["plan_card"]["state"] == "active"
    assert result.final["study_plan"]["task_count"] >= 5
