from __future__ import annotations

from app.services.tools import lookup, to_deepseek_tools
from tests.helpers import auth_headers, create_home_thread


def test_tool_registry_exports_runtime_v2_tools() -> None:
    tools = to_deepseek_tools()
    names = {tool["function"]["name"] for tool in tools}

    assert names == {
        "get_today_plan",
        "get_mastery_summary",
        "classify_ad_hoc_intent",
        "fetch_concept_explanation",
        "write_learning_activity",
    }
    assert lookup("get_today_plan") is not None
    assert lookup("get_today_plan").is_side_effect is False
    assert lookup("get_mastery_summary").is_side_effect is False
    assert tools[0]["type"] == "function"
    assert "parameters" in tools[0]["function"]


def test_removed_home_inline_endpoint_returns_gone(app_client, sqlite_engine) -> None:
    home = create_home_thread(app_client)

    response = app_client.post(f"/api/v1/threads/{home['id']}/inline", headers=auth_headers())

    assert response.status_code == 410
    assert response.json()["detail"]["code"] == "inline_removed"
