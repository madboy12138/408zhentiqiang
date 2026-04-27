from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select

from app.models import Message, Thread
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


def test_home_sticky_composer_endpoint_creates_reuses_home_inline(app_client, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    home = create_home_thread(app_client)

    first = app_client.post(f"/api/v1/threads/{home['id']}/inline", headers=auth_headers())
    second = app_client.post(f"/api/v1/threads/{home['id']}/inline", headers=auth_headers())

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["kind"] == "inline"
    assert first.json()["parent_thread_id"] == home["id"]
    assert second.json()["id"] == first.json()["id"]
    with SessionLocal() as db:
        system_message = db.scalar(
            select(Message).where(Message.thread_id == UUID(first.json()["id"]), Message.role == "system")
        )
        inline_count = db.scalar(select(func.count()).select_from(Thread).where(Thread.kind == "inline"))

    snapshot = system_message.meta["context_snapshot"]
    assert snapshot["source"] == "home"
    assert snapshot["card_id"] == "home_sticky_composer"
    assert inline_count == 1
