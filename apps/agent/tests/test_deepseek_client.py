from __future__ import annotations

import pytest

from app.core.config import settings
from app.services import deepseek


@pytest.mark.asyncio
async def test_request_tool_completion_rejects_reasoner_before_http(monkeypatch) -> None:
    def fail_async_client(*_args, **_kwargs):
        raise AssertionError("HTTP client should not be constructed")

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(deepseek.httpx, "AsyncClient", fail_async_client)

    with pytest.raises(deepseek.DeepSeekError) as exc_info:
        await deepseek.request_tool_completion(
            model="DeepSeek-Reasoner",
            messages=[{"role": "user", "content": "submit"}],
            tools=[{"type": "function", "function": {"name": "submit", "parameters": {"type": "object"}}}],
            tool_choice={"type": "function", "function": {"name": "submit"}},
        )

    assert exc_info.value.code == "model_tool_calling_unsupported"
    assert "deepseek-v4-pro" in exc_info.value.message


def test_extract_first_tool_call_accepts_object_arguments() -> None:
    tool_call = deepseek._extract_first_tool_call(
        {
            "tool_calls": [
                {
                    "id": "call-1",
                    "function": {
                        "name": "submit",
                        "arguments": {"rationale": "ok", "tasks": []},
                    },
                }
            ]
        }
    )

    assert tool_call.name == "submit"
    assert tool_call.arguments == {"rationale": "ok", "tasks": []}


@pytest.mark.asyncio
async def test_request_tool_completion_omits_forced_tool_choice_for_v4(monkeypatch) -> None:
    payloads: list[dict] = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": "submit",
                                        "arguments": {"ok": True},
                                    }
                                }
                            ]
                        }
                    }
                ]
            }

    class FakeClient:
        def __init__(self, *_args, **_kwargs) -> None:
            return None

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def post(self, *_args, **kwargs) -> FakeResponse:
            payloads.append(kwargs["json"])
            return FakeResponse()

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(deepseek.httpx, "AsyncClient", FakeClient)

    tool_call = await deepseek.request_tool_completion(
        model="deepseek-v4-flash",
        messages=[{"role": "user", "content": "submit"}],
        tools=[{"type": "function", "function": {"name": "submit", "parameters": {"type": "object"}}}],
        tool_choice={"type": "function", "function": {"name": "submit"}},
    )

    assert tool_call.name == "submit"
    assert tool_call.arguments == {"ok": True}
    assert payloads[0]["tools"]
    assert "tool_choice" not in payloads[0]


@pytest.mark.asyncio
async def test_json_completion_tool_choice_none_omits_tools_for_v4(monkeypatch) -> None:
    payloads: list[dict] = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"content": '{"route_kind":"chat"}'}}]}

    class FakeClient:
        def __init__(self, *_args, **_kwargs) -> None:
            return None

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def post(self, *_args, **kwargs) -> FakeResponse:
            payloads.append(kwargs["json"])
            return FakeResponse()

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(deepseek.httpx, "AsyncClient", FakeClient)

    result = await deepseek.chat_completion_json(
        model="deepseek-v4-flash",
        messages=[{"role": "user", "content": "route"}],
        tools=[{"type": "function", "function": {"name": "route", "parameters": {"type": "object"}}}],
        tool_choice="none",
    )

    assert result == {"route_kind": "chat"}
    assert "tools" not in payloads[0]
    assert "tool_choice" not in payloads[0]
    assert payloads[0]["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
async def test_request_tool_completion_wraps_single_chat_message_text(monkeypatch) -> None:
    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"content": "可以，今天先做 40 分钟数据结构。"}}]}

    class FakeClient:
        def __init__(self, *_args, **_kwargs) -> None:
            return None

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def post(self, *_args, **_kwargs) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(deepseek.httpx, "AsyncClient", FakeClient)

    tool_call = await deepseek.request_tool_completion(
        model="deepseek-v4-flash",
        messages=[{"role": "user", "content": "chat"}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "push_chat_message",
                    "parameters": {
                        "type": "object",
                        "required": ["chat_message"],
                        "properties": {"chat_message": {"type": "string"}},
                    },
                },
            }
        ],
        tool_choice={"type": "function", "function": {"name": "push_chat_message"}},
    )

    assert tool_call.name == "push_chat_message"
    assert tool_call.arguments == {"chat_message": "可以，今天先做 40 分钟数据结构。"}


@pytest.mark.asyncio
async def test_request_tool_completion_retries_malformed_arguments(monkeypatch) -> None:
    bodies = [
        {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "submit",
                                    "arguments": "{not json",
                                }
                            }
                        ]
                    }
                }
            ]
        },
        {
            "choices": [
                {
                    "message": {
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "submit",
                                    "arguments": '{"ok": true}',
                                }
                            }
                        ]
                    }
                }
            ]
        },
    ]

    class FakeResponse:
        def __init__(self, body: dict) -> None:
            self._body = body

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._body

    class FakeClient:
        calls = 0

        def __init__(self, *_args, **_kwargs) -> None:
            return None

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def post(self, *_args, **_kwargs) -> FakeResponse:
            body = bodies[FakeClient.calls]
            FakeClient.calls += 1
            return FakeResponse(body)

    async def noop_sleep(*_args, **_kwargs) -> None:
        return None

    monkeypatch.setattr(settings, "deepseek_api_key", "test-key")
    monkeypatch.setattr(deepseek.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(deepseek.asyncio, "sleep", noop_sleep)

    tool_call = await deepseek.request_tool_completion(
        model="deepseek-v4-pro",
        messages=[{"role": "user", "content": "submit"}],
        tools=[{"type": "function", "function": {"name": "submit", "parameters": {"type": "object"}}}],
        tool_choice={"type": "function", "function": {"name": "submit"}},
        max_retries=1,
    )

    assert FakeClient.calls == 2
    assert tool_call.name == "submit"
    assert tool_call.arguments == {"ok": True}
