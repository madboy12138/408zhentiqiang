from __future__ import annotations

from pathlib import Path

import pytest

from tests.fakes import ScriptedLLM, load_llm_script


SCRIPT_DIR = Path(__file__).parent / "fixtures" / "llm_scripts"


def _tool(name: str) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    }


def test_llm_script_fixtures_are_valid() -> None:
    scripts = sorted(SCRIPT_DIR.glob("*.json"))
    assert scripts
    for script_path in scripts:
        script = load_llm_script(script_path)
        assert script.name
        assert script.steps


@pytest.mark.asyncio
async def test_scripted_llm_replays_json_and_tool_calls() -> None:
    scripted_llm = ScriptedLLM.from_file(SCRIPT_DIR / "conversation_chat_smoke.json")

    route = await scripted_llm.chat_completion_json(
        messages=[
            {"role": "system", "content": "Route the user request."},
            {"role": "user", "content": "今天不想写题"},
        ],
        tools=[_tool("route_request")],
    )
    tool_call = await scripted_llm.chat_completion_tool(
        messages=[{"role": "user", "content": "Deliver the assistant message."}],
        tools=[_tool("push_chat_message")],
    )

    assert route["route_kind"] == "chat"
    assert tool_call.name == "push_chat_message"
    assert tool_call.arguments["chat_message"] == "可以，今天先降强度，做一组轻量复习。"
    assert [call["method"] for call in scripted_llm.calls] == [
        "chat_completion_json",
        "chat_completion_tool",
    ]
    scripted_llm.assert_all_used()


@pytest.mark.asyncio
async def test_scripted_llm_fails_when_call_order_drifts() -> None:
    scripted_llm = ScriptedLLM.from_steps(
        {
            "id": "first-step",
            "method": "chat_completion_json",
            "response": {"json": {"ok": True}},
        }
    )

    with pytest.raises(AssertionError, match="expected chat_completion_json, got chat_completion_tool"):
        await scripted_llm.chat_completion_tool(messages=[], tools=[])


def test_scripted_llm_fails_when_steps_are_left_unused() -> None:
    scripted_llm = ScriptedLLM.from_steps(
        {
            "id": "unused-step",
            "method": "chat_completion_json",
            "response": {"json": {"ok": True}},
        }
    )

    with pytest.raises(AssertionError, match="unused-step"):
        scripted_llm.assert_all_used()


@pytest.mark.asyncio
async def test_scripted_llm_replays_stream_chunks() -> None:
    scripted_llm = ScriptedLLM.from_steps(
        {
            "id": "stream-step",
            "method": "stream_chat_completion",
            "response": {
                "stream": [
                    {"text_delta": "先看题干"},
                    {"text_delta": "，再定位考点。", "finish_reason": "stop"},
                ]
            },
        }
    )

    chunks = [chunk async for chunk in scripted_llm.stream_chat_completion(messages=[])]

    assert [chunk.text_delta for chunk in chunks] == ["先看题干", "，再定位考点。"]
    assert chunks[-1].finish_reason == "stop"
    scripted_llm.assert_all_used()
