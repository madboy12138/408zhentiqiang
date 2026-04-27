from __future__ import annotations

import json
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
        if "state" in payload:
            return {
                "fields": {
                    "sections": [
                        {"section": "DS", "level": "basic"},
                        {"section": "CO", "level": "basic"},
                        {"section": "OS", "level": "basic"},
                        {"section": "CN", "level": "basic"},
                    ],
                    "profile": {
                        "daily_minutes_weekday": 90,
                        "daily_minutes_weekend": 180,
                        "learning_mode": "sequential",
                        "primary_subject": "DS",
                        "exam_year": 2027,
                    },
                },
                "intent": "skip_to_plan",
                "ambiguity_flags": [],
                "rejected_field_names": [],
            }
        return {"reply": "好的，正在为你生成计划。"}

    async def fake_request_tool_completion(*, messages, **_kwargs):
        payload = json.loads(messages[-1]["content"])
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

    assert result.status == "passed"
    assert result.final["plan_generation"]["status"] == "succeeded"
    assert result.final["plan_card"]["state"] == "active"
    assert result.final["study_plan"]["task_count"] == 7
