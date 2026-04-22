from __future__ import annotations

import pytest

from app.core.config import settings
from app.services.llm_plan import generate_plan_preview


@pytest.mark.asyncio
async def test_llm_plan_degrades_when_api_key_is_empty(monkeypatch) -> None:
    monkeypatch.setattr(settings, "deepseek_api_key", "")
    monkeypatch.setattr("app.services.llm_plan._load_plan_context_sync", lambda **_kwargs: {})

    outcome = await generate_plan_preview(user_id=42, diagnostic_test_id="00000000-0000-0000-0000-000000000001")

    assert outcome.status == "failed"
    assert outcome.error_code == "missing_api_key"
    assert outcome.tasks == []


@pytest.mark.asyncio
async def test_llm_plan_degrades_on_schema_violation(monkeypatch) -> None:
    async def _fake_request_plan_json(**_kwargs):
        return {"rationale": "计划太短", "tasks": []}

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr("app.services.llm_plan._load_plan_context_sync", lambda **_kwargs: {})
    monkeypatch.setattr("app.services.llm_plan.request_plan_json", _fake_request_plan_json)

    outcome = await generate_plan_preview(user_id=42, diagnostic_test_id="00000000-0000-0000-0000-000000000001")

    assert outcome.status == "failed"
    assert outcome.error_code == "schema_violation"
    assert outcome.rationale == "计划暂未生成完整。可以稍后重新生成计划。"
    assert outcome.error_message == "计划生成结果不完整，请点击重新生成。"
    assert "GeneratedPlan" not in outcome.error_message
    assert outcome.tasks == []
