from __future__ import annotations

import httpx

from zhentiqiang_llm import (
    AGENT_DEFAULT_TASK,
    AGENT_GENERATOR_TASK,
    LLMError,
    OpenAICompatibleClient,
    StreamChunk,
    ToolCall,
    ToolCallAssembler,
    format_http_failure_message,
)

from app.core.config import llm_task_config, settings


DeepSeekError = LLMError


def _json_http_timeout(timeout_seconds: int | None = None) -> httpx.Timeout:
    config = llm_task_config(AGENT_DEFAULT_TASK)
    read_timeout = float(timeout_seconds or config.timeout_seconds)
    connect_timeout = min(float(config.connect_timeout_seconds), read_timeout)
    return httpx.Timeout(read_timeout, connect=connect_timeout, write=2.0, pool=1.0)


def _client(task: str) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(llm_task_config(task))


def _http_failure_message(status_code: int, response_text: str | None = None) -> str:
    config = llm_task_config(AGENT_DEFAULT_TASK)
    return format_http_failure_message(
        status_code,
        response_text,
        api_key_env_name=config.api_key_env_name,
        api_key_value=config.api_key,
    )


async def request_json_completion(
    *,
    messages: list[dict],
    timeout_seconds: int | None = None,
    temperature: float = 0.2,
    max_retries: int | None = None,
    response_format: dict | None = None,
    model: str | None = None,
    tools: list[dict] | None = None,
    tool_choice: str | dict | None = None,
    thinking: dict | None = None,
    task: str = AGENT_DEFAULT_TASK,
) -> dict:
    effective_max_retries = int(settings.llm_plan_max_retries if max_retries is None else max_retries)
    return await _client(task).request_json_completion(
        messages=messages,
        timeout_seconds=timeout_seconds,
        temperature=temperature,
        max_retries=effective_max_retries,
        response_format=response_format,
        model=model,
        tools=tools,
        tool_choice=tool_choice,
        thinking=thinking,
    )


async def request_plan_json(*, messages: list[dict], timeout_seconds: int | None = None) -> dict:
    return await request_json_completion(
        messages=messages,
        timeout_seconds=timeout_seconds,
        temperature=0.2,
        task=AGENT_GENERATOR_TASK,
    )


async def chat_completion_json(
    *,
    messages: list[dict],
    timeout_seconds: int | None = None,
    temperature: float = 0.1,
    response_format: dict | None = None,
    model: str | None = None,
    tools: list[dict] | None = None,
    tool_choice: str | dict | None = None,
    thinking: dict | None = None,
    task: str = AGENT_DEFAULT_TASK,
) -> dict:
    return await request_json_completion(
        messages=messages,
        timeout_seconds=timeout_seconds,
        temperature=temperature,
        max_retries=0,
        response_format=response_format,
        model=model,
        tools=tools,
        tool_choice=tool_choice,
        thinking=thinking,
        task=task,
    )


async def request_tool_completion(
    *,
    messages: list[dict],
    tools: list[dict],
    timeout_seconds: int | None = None,
    temperature: float = 0.1,
    max_retries: int | None = None,
    model: str | None = None,
    tool_choice: str | dict | None = None,
    thinking: dict | None = None,
    task: str = AGENT_DEFAULT_TASK,
) -> ToolCall:
    effective_max_retries = int(settings.llm_plan_max_retries if max_retries is None else max_retries)
    return await _client(task).request_tool_completion(
        messages=messages,
        tools=tools,
        timeout_seconds=timeout_seconds,
        temperature=temperature,
        max_retries=effective_max_retries,
        model=model,
        tool_choice=tool_choice,
        thinking=thinking,
    )


async def chat_completion_tool(
    *,
    messages: list[dict],
    tools: list[dict],
    timeout_seconds: int | None = None,
    temperature: float = 0.1,
    model: str | None = None,
    tool_choice: str | dict | None = None,
    thinking: dict | None = None,
    task: str = AGENT_DEFAULT_TASK,
) -> ToolCall:
    return await request_tool_completion(
        messages=messages,
        tools=tools,
        timeout_seconds=timeout_seconds,
        temperature=temperature,
        max_retries=0,
        model=model,
        tool_choice=tool_choice,
        thinking=thinking,
        task=task,
    )


async def stream_chat_completion(
    *,
    messages: list[dict],
    timeout_seconds: int | None = None,
    idle_timeout_seconds: int | None = None,
    tools: list[dict] | None = None,
    tool_choice: str | dict | None = None,
    thinking: dict | None = None,
    task: str = AGENT_DEFAULT_TASK,
):
    async for chunk in _client(task).stream_chat_completion(
        messages=messages,
        timeout_seconds=timeout_seconds,
        idle_timeout_seconds=idle_timeout_seconds,
        tools=tools,
        tool_choice=tool_choice,
        thinking=thinking,
    ):
        yield chunk
