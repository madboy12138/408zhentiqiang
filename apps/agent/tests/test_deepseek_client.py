from __future__ import annotations

import pytest
from zhentiqiang_llm import AGENT_DEFAULT_TASK, LLMError, LLMTaskConfig, OpenAICompatibleClient
from zhentiqiang_llm import client as llm_client


def _config(*, model: str = "deepseek-v4-pro") -> LLMTaskConfig:
    return LLMTaskConfig(
        task=AGENT_DEFAULT_TASK,
        api_key="test-key",
        base_url="https://llm.test/v1",
        model=model,
        timeout_seconds=10,
        connect_timeout_seconds=2,
    )


def test_extract_json_object_handles_fenced_content() -> None:
    assert llm_client.extract_json_object('```json\n{"ok": true, "count": 2}\n```') == {"ok": True, "count": 2}


def test_tool_call_assembler_collects_streamed_arguments() -> None:
    assembler = llm_client.ToolCallAssembler()

    assembler.feed([
        {"index": 0, "id": "call-1", "function": {"name": "submit", "arguments": '{"ok"'}},
        {"index": 1, "id": "call-2", "function": {"name": "skip", "arguments": "{}"}},
    ])
    assembler.feed([{"index": 0, "function": {"arguments": ":true}"}}])

    assert assembler.finalize() == [
        {"id": "call-1", "name": "submit", "arguments": '{"ok":true}'},
        {"id": "call-2", "name": "skip", "arguments": "{}"},
    ]


def test_http_failure_message_redacts_provider_key() -> None:
    message = llm_client.format_http_failure_message(
        401,
        '{"error":{"message":"invalid API key sk-test-secret-123456789"}}',
        api_key_env_name="LLM_AGENT_DEFAULT_API_KEY",
        api_key_value="sk-test-secret-123456789",
    )

    assert "LLM_AGENT_DEFAULT_API_KEY" in message
    assert "sk-test-secret-123456789" not in message
    assert "<redacted_api_key>" in message


def test_sync_http_error_redacts_provider_key(monkeypatch) -> None:
    class FakeResponse:
        status_code = 401
        content = b'{"error":{"message":"invalid API key sk-test-secret-123456789"}}'
        text = content.decode("utf-8")

        def json(self) -> dict:
            return {"error": {"message": "invalid API key sk-test-secret-123456789"}}

    class FakeClient:
        def __init__(self, *_args, **_kwargs) -> None:
            return None

        def __enter__(self) -> "FakeClient":
            return self

        def __exit__(self, *_args) -> None:
            return None

        def post(self, *_args, **_kwargs) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr(llm_client.httpx, "Client", FakeClient)

    with pytest.raises(LLMError) as exc_info:
        OpenAICompatibleClient(_config()).request_json_completion_sync(
            messages=[{"role": "user", "content": "hello"}]
        )

    assert exc_info.value.code == "http_401"
    assert "LLM_AGENT_DEFAULT_API_KEY" in exc_info.value.message
    assert "sk-test-secret-123456789" not in exc_info.value.message
    assert "<redacted_api_key>" in exc_info.value.message


@pytest.mark.asyncio
async def test_request_tool_completion_rejects_reasoner_before_http(monkeypatch) -> None:
    def fail_async_client(*_args, **_kwargs):
        raise AssertionError("HTTP client should not be constructed")

    monkeypatch.setattr(llm_client.httpx, "AsyncClient", fail_async_client)

    with pytest.raises(LLMError) as exc_info:
        await OpenAICompatibleClient(_config(model="DeepSeek-Reasoner")).request_tool_completion(
            messages=[{"role": "user", "content": "submit"}],
            tools=[{"type": "function", "function": {"name": "submit", "parameters": {"type": "object"}}}],
            tool_choice={"type": "function", "function": {"name": "submit"}},
        )

    assert exc_info.value.code == "model_tool_calling_unsupported"


@pytest.mark.asyncio
async def test_request_tool_completion_omits_forced_tool_choice_for_v4(monkeypatch) -> None:
    payloads: list[dict] = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"choices": [{"message": {"tool_calls": [{"function": {"name": "submit", "arguments": {"ok": True}}}]}}]}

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

    monkeypatch.setattr(llm_client.httpx, "AsyncClient", FakeClient)

    tool_call = await OpenAICompatibleClient(_config(model="deepseek-v4-flash")).request_tool_completion(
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

    monkeypatch.setattr(llm_client.httpx, "AsyncClient", FakeClient)

    result = await OpenAICompatibleClient(_config(model="deepseek-v4-flash")).request_json_completion(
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

    monkeypatch.setattr(llm_client.httpx, "AsyncClient", FakeClient)

    tool_call = await OpenAICompatibleClient(_config(model="deepseek-v4-flash")).request_tool_completion(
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
        {"choices": [{"message": {"tool_calls": [{"function": {"name": "submit", "arguments": "{not json"}}]}}]},
        {"choices": [{"message": {"tool_calls": [{"function": {"name": "submit", "arguments": '{"ok": true}'}}]}}]},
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

    monkeypatch.setattr(llm_client.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(llm_client.asyncio, "sleep", noop_sleep)

    tool_call = await OpenAICompatibleClient(_config()).request_tool_completion(
        messages=[{"role": "user", "content": "submit"}],
        tools=[{"type": "function", "function": {"name": "submit", "parameters": {"type": "object"}}}],
        tool_choice={"type": "function", "function": {"name": "submit"}},
        max_retries=1,
    )

    assert FakeClient.calls == 2
    assert tool_call.name == "submit"
    assert tool_call.arguments == {"ok": True}


@pytest.mark.asyncio
async def test_stream_chat_completion_yields_text_and_usage(monkeypatch) -> None:
    class FakeStreamResponse:
        status_code = 200

        async def __aenter__(self) -> "FakeStreamResponse":
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def aiter_lines(self):
            yield 'data: {"choices":[{"delta":{"content":"你好"}}]}'
            yield 'data: {"choices":[{"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":2,"completion_tokens":3}}'
            yield "data: [DONE]"

    class FakeClient:
        def __init__(self, *_args, **_kwargs) -> None:
            return None

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        def stream(self, *_args, **_kwargs) -> FakeStreamResponse:
            return FakeStreamResponse()

    monkeypatch.setattr(llm_client.httpx, "AsyncClient", FakeClient)

    chunks = [
        chunk
        async for chunk in OpenAICompatibleClient(_config()).stream_chat_completion(
            messages=[{"role": "user", "content": "hello"}]
        )
    ]

    assert chunks[0].text_delta == "你好"
    assert chunks[1].finish_reason == "stop"
    assert chunks[1].usage == {"prompt": 2, "completion": 3}
