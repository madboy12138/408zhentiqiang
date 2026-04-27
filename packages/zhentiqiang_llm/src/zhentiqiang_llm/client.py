from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any, AsyncIterator

import httpx

from zhentiqiang_llm.config import LLMTaskConfig


class LLMError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class StreamChunk:
    text_delta: str = ""
    tool_call_delta: list[dict] | None = None
    usage: dict | None = None
    finish_reason: str | None = None


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict
    id: str | None = None


class ToolCallAssembler:
    def __init__(self) -> None:
        self.items: dict[int, dict] = {}

    def feed(self, tool_call_deltas: list[dict] | None) -> None:
        if not isinstance(tool_call_deltas, list):
            return
        for item in tool_call_deltas:
            if not isinstance(item, dict):
                continue
            try:
                index = int(item.get("index") or 0)
            except (TypeError, ValueError):
                index = 0
            slot = self.items.setdefault(index, {"id": None, "name": None, "arguments": ""})
            if item.get("id"):
                slot["id"] = str(item["id"])
            function = item.get("function") if isinstance(item.get("function"), dict) else {}
            if function.get("name"):
                slot["name"] = str(function["name"])
            if function.get("arguments"):
                slot["arguments"] += str(function["arguments"])

    def finalize(self) -> list[dict]:
        return [value for _, value in sorted(self.items.items())]


def _provider_error_message(response_text: str | None) -> str:
    if not response_text:
        return ""
    try:
        body = json.loads(response_text)
    except json.JSONDecodeError:
        return response_text.strip()[:300]
    error = body.get("error") if isinstance(body, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    return str(message or "").strip()[:300]


def _redact_secret(text: str, *, api_key_value: str | None = None) -> str:
    redacted = str(text or "")
    secret = str(api_key_value or "").strip()
    if secret:
        redacted = redacted.replace(secret, "<redacted_api_key>")
    redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]{8,}", "Bearer <redacted_api_key>", redacted)
    redacted = re.sub(r"\bsk-[A-Za-z0-9._~+/=-]{8,}", "sk-<redacted_api_key>", redacted)
    return redacted


def format_http_failure_message(
    status_code: int,
    response_text: str | None = None,
    *,
    api_key_env_name: str = "LLM_API_KEY",
    api_key_value: str | None = None,
) -> str:
    provider_message = _redact_secret(_provider_error_message(response_text), api_key_value=api_key_value)
    if status_code == 401:
        message = f"LLM 鉴权失败，请检查 {api_key_env_name} 是否已更新并重启服务"
    elif status_code == 402:
        message = "LLM 账户额度不足或模型未开通"
    elif status_code == 429:
        message = "LLM 请求过于频繁，请稍后重试"
    elif status_code >= 500:
        message = "LLM 服务暂不可用，请稍后重试"
    else:
        message = f"LLM 请求失败（HTTP {status_code}）"
    return f"{message}: {provider_message}" if provider_message else message


def _normalized_model_name(model: str | None) -> str:
    return str(model or "").strip().lower()


def _is_tool_calling_unsupported_model(model: str | None) -> bool:
    return _normalized_model_name(model).startswith("deepseek-reasoner")


def _does_not_support_tool_choice(model: str | None) -> bool:
    return _normalized_model_name(model).startswith("deepseek-v4-")


def _tool_payload_for_model(
    *,
    model: str | None,
    tools: list[dict] | None,
    tool_choice: str | dict | None,
) -> tuple[list[dict] | None, str | dict | None]:
    if tool_choice is None or not _does_not_support_tool_choice(model):
        return tools, tool_choice
    if tool_choice == "none":
        return None, None
    return tools, None


def _ensure_tool_calling_supported(model: str | None) -> None:
    if _is_tool_calling_unsupported_model(model):
        raise LLMError(
            "model_tool_calling_unsupported",
            "当前 LLM 模型不支持工具调用，请联系管理员检查模型配置。",
        )


def _is_retryable_response_error(exc: LLMError) -> bool:
    return exc.code in {"invalid_json", "missing_tool_call"}


def extract_json_object(text: str) -> dict[str, Any]:
    cleaned = str(text or "").strip()
    if not cleaned:
        raise LLMError("invalid_json", "LLM 没有返回内容")
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if match is None:
            raise LLMError("invalid_json", "LLM 返回的内容不是合法 JSON") from exc
        try:
            value = json.loads(match.group(0))
        except json.JSONDecodeError as nested_exc:
            raise LLMError("invalid_json", "LLM 返回的内容不是合法 JSON") from nested_exc
    if not isinstance(value, dict):
        raise LLMError("invalid_json", "LLM 返回的 JSON 根节点不是 object")
    return value


def _extract_json_object_value(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    return extract_json_object(str(value or "{}"))


def _extract_first_tool_call(message: dict) -> ToolCall:
    tool_calls = message.get("tool_calls") if isinstance(message, dict) else None
    if not isinstance(tool_calls, list) or not tool_calls:
        raise LLMError("missing_tool_call", "LLM 未返回 tool_call")

    first = tool_calls[0] if isinstance(tool_calls[0], dict) else {}
    function = first.get("function") if isinstance(first.get("function"), dict) else {}
    name = str(function.get("name") or "").strip()
    if not name:
        raise LLMError("missing_tool_call", "LLM tool_call 缺少 function.name")
    arguments = _extract_json_object_value(function.get("arguments"))
    raw_id = first.get("id")
    return ToolCall(name=name, arguments=arguments, id=str(raw_id) if raw_id else None)


def _single_text_tool_field(tools: list[dict]) -> tuple[str, str] | None:
    if len(tools) != 1:
        return None
    function = tools[0].get("function") if isinstance(tools[0], dict) else {}
    if not isinstance(function, dict):
        return None
    name = str(function.get("name") or "").strip()
    parameters = function.get("parameters") if isinstance(function.get("parameters"), dict) else {}
    properties = parameters.get("properties") if isinstance(parameters.get("properties"), dict) else {}
    required = parameters.get("required") if isinstance(parameters.get("required"), list) else []
    if name and "chat_message" in properties and (not required or "chat_message" in required):
        return name, "chat_message"
    return None


def _tool_call_from_content(message: dict, tools: list[dict]) -> ToolCall | None:
    target = _single_text_tool_field(tools)
    if target is None:
        return None
    content = str(message.get("content") or "").strip() if isinstance(message, dict) else ""
    if not content:
        return None
    name, field = target
    try:
        arguments = extract_json_object(content)
    except LLMError:
        arguments = {field: content}
    return ToolCall(name=name, arguments=arguments)


def _extract_tool_call(message: dict, tools: list[dict]) -> ToolCall:
    try:
        return _extract_first_tool_call(message)
    except LLMError as exc:
        if exc.code != "missing_tool_call":
            raise
        fallback = _tool_call_from_content(message, tools)
        if fallback is not None:
            return fallback
        raise


def _normalize_usage(raw_usage: Any) -> dict | None:
    if not isinstance(raw_usage, dict):
        return None
    prompt = raw_usage.get("prompt") if "prompt" in raw_usage else raw_usage.get("prompt_tokens")
    completion = (
        raw_usage.get("completion")
        if "completion" in raw_usage
        else raw_usage.get("completion_tokens")
    )
    try:
        return {"prompt": int(prompt or 0), "completion": int(completion or 0)}
    except (TypeError, ValueError):
        return {"prompt": 0, "completion": 0}


class OpenAICompatibleClient:
    def __init__(self, config: LLMTaskConfig) -> None:
        self.config = config

    def _resolved_config(
        self,
        *,
        model: str | None = None,
        timeout_seconds: int | float | None = None,
    ) -> LLMTaskConfig:
        return self.config.with_model(model).with_timeout(timeout_seconds)

    def _headers(self, config: LLMTaskConfig) -> dict[str, str]:
        api_key = config.api_key.strip()
        if not api_key:
            raise LLMError("missing_api_key", f"{config.api_key_env_name} 为空")
        return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    def _json_http_timeout(self, config: LLMTaskConfig) -> httpx.Timeout:
        timeout = float(config.timeout_seconds)
        return httpx.Timeout(
            timeout,
            connect=min(timeout, float(config.connect_timeout_seconds)),
            read=timeout,
            write=2.0,
            pool=1.0,
        )

    def _stream_http_timeout(
        self,
        config: LLMTaskConfig,
        *,
        idle_timeout_seconds: int | float | None = None,
    ) -> httpx.Timeout:
        timeout = float(config.timeout_seconds)
        idle_timeout = float(idle_timeout_seconds or timeout)
        return httpx.Timeout(
            timeout,
            connect=min(timeout, float(config.connect_timeout_seconds)),
            read=idle_timeout,
            write=timeout,
            pool=timeout,
        )

    def _payload(
        self,
        *,
        config: LLMTaskConfig,
        messages: list[dict],
        temperature: float,
        response_format: dict | None = None,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
        thinking: dict | None = None,
        stream: bool = False,
        use_json_response_format: bool = True,
    ) -> dict:
        if tools is not None or tool_choice is not None:
            _ensure_tool_calling_supported(config.model)
        payload_tools, payload_tool_choice = _tool_payload_for_model(
            model=config.model,
            tools=tools,
            tool_choice=tool_choice,
        )
        payload: dict[str, Any] = {
            "model": config.model,
            "messages": messages,
            "temperature": temperature,
        }
        if stream:
            payload["stream"] = True
        if response_format is not None:
            payload["response_format"] = response_format
        elif use_json_response_format and payload_tools is None and not stream:
            payload["response_format"] = {"type": "json_object"}
        if payload_tools is not None:
            payload["tools"] = payload_tools
        if payload_tool_choice is not None:
            payload["tool_choice"] = payload_tool_choice
        if thinking is not None:
            payload["thinking"] = thinking
        return payload

    async def request_json_completion(
        self,
        *,
        messages: list[dict],
        timeout_seconds: int | float | None = None,
        temperature: float = 0.2,
        max_retries: int = 0,
        response_format: dict | None = None,
        model: str | None = None,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
        thinking: dict | None = None,
        use_json_response_format: bool = True,
    ) -> dict:
        config = self._resolved_config(model=model, timeout_seconds=timeout_seconds)
        payload = self._payload(
            config=config,
            messages=messages,
            temperature=temperature,
            response_format=response_format,
            tools=tools,
            tool_choice=tool_choice,
            thinking=thinking,
            use_json_response_format=use_json_response_format,
        )
        headers = self._headers(config)
        attempts = int(max_retries) + 1
        last_error: Exception | None = None
        error_code = "http_error"
        error_message = "LLM 请求失败"
        async with httpx.AsyncClient(timeout=self._json_http_timeout(config), trust_env=config.trust_env) as client:
            for attempt in range(attempts):
                try:
                    response = await client.post(config.chat_completions_url, headers=headers, json=payload)
                    response.raise_for_status()
                    body = response.json()
                    message = body["choices"][0]["message"]
                    tool_calls = message.get("tool_calls") if isinstance(message, dict) else None
                    if isinstance(tool_calls, list) and tool_calls:
                        function = tool_calls[0].get("function") if isinstance(tool_calls[0], dict) else {}
                        arguments = function.get("arguments") if isinstance(function, dict) else None
                        return _extract_json_object_value(arguments)
                    return extract_json_object(str(message.get("content") or ""))
                except httpx.TimeoutException as exc:
                    last_error = exc
                    error_code = "timeout"
                    error_message = "LLM 请求超时"
                except httpx.HTTPStatusError as exc:
                    last_error = exc
                    error_code = f"http_{exc.response.status_code}"
                    error_message = format_http_failure_message(
                        exc.response.status_code,
                        exc.response.text,
                        api_key_env_name=config.api_key_env_name,
                        api_key_value=config.api_key,
                    )
                except LLMError as exc:
                    last_error = exc
                    error_code = exc.code
                    error_message = exc.message
                    if not _is_retryable_response_error(exc) or attempt >= attempts - 1:
                        raise
                except (KeyError, TypeError, ValueError) as exc:
                    last_error = LLMError("invalid_json", "LLM 响应结构不合法")
                    error_code = last_error.code
                    error_message = last_error.message
                    if attempt >= attempts - 1:
                        raise last_error from exc
                if attempt < attempts - 1:
                    await asyncio.sleep(0.4 * (attempt + 1))
        raise LLMError(error_code, error_message) from last_error

    async def request_tool_completion(
        self,
        *,
        messages: list[dict],
        tools: list[dict],
        timeout_seconds: int | float | None = None,
        temperature: float = 0.1,
        max_retries: int = 0,
        model: str | None = None,
        tool_choice: str | dict | None = None,
        thinking: dict | None = None,
    ) -> ToolCall:
        config = self._resolved_config(model=model, timeout_seconds=timeout_seconds)
        payload = self._payload(
            config=config,
            messages=messages,
            temperature=temperature,
            tools=tools,
            tool_choice=tool_choice,
            thinking=thinking,
        )
        headers = self._headers(config)
        attempts = int(max_retries) + 1
        last_error: Exception | None = None
        error_code = "http_error"
        error_message = "LLM 请求失败"
        async with httpx.AsyncClient(timeout=self._json_http_timeout(config), trust_env=config.trust_env) as client:
            for attempt in range(attempts):
                try:
                    response = await client.post(config.chat_completions_url, headers=headers, json=payload)
                    response.raise_for_status()
                    body = response.json()
                    message = body["choices"][0]["message"]
                    if not isinstance(message, dict):
                        raise LLMError("invalid_json", "LLM 响应结构不合法")
                    return _extract_tool_call(message, tools)
                except httpx.TimeoutException as exc:
                    last_error = exc
                    error_code = "timeout"
                    error_message = "LLM 请求超时"
                except httpx.HTTPStatusError as exc:
                    last_error = exc
                    error_code = f"http_{exc.response.status_code}"
                    error_message = format_http_failure_message(
                        exc.response.status_code,
                        exc.response.text,
                        api_key_env_name=config.api_key_env_name,
                        api_key_value=config.api_key,
                    )
                except LLMError as exc:
                    last_error = exc
                    error_code = exc.code
                    error_message = exc.message
                    if not _is_retryable_response_error(exc) or attempt >= attempts - 1:
                        raise
                except (KeyError, TypeError, ValueError) as exc:
                    last_error = LLMError("invalid_json", "LLM 响应结构不合法")
                    error_code = last_error.code
                    error_message = last_error.message
                    if attempt >= attempts - 1:
                        raise last_error from exc
                if attempt < attempts - 1:
                    await asyncio.sleep(0.4 * (attempt + 1))
        raise LLMError(error_code, error_message) from last_error

    async def stream_chat_completion(
        self,
        *,
        messages: list[dict],
        timeout_seconds: int | float | None = None,
        idle_timeout_seconds: int | float | None = None,
        temperature: float = 0.3,
        model: str | None = None,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
        thinking: dict | None = None,
    ) -> AsyncIterator[StreamChunk]:
        config = self._resolved_config(model=model, timeout_seconds=timeout_seconds)
        payload = self._payload(
            config=config,
            messages=messages,
            temperature=temperature,
            tools=tools,
            tool_choice=tool_choice,
            thinking=thinking,
            stream=True,
        )
        headers = self._headers(config)
        try:
            async with httpx.AsyncClient(
                timeout=self._stream_http_timeout(config, idle_timeout_seconds=idle_timeout_seconds),
                trust_env=config.trust_env,
            ) as client:
                async with client.stream("POST", config.chat_completions_url, headers=headers, json=payload) as response:
                    if response.status_code != 200:
                        await response.aread()
                        raise LLMError(
                            f"http_{response.status_code}",
                            format_http_failure_message(
                                response.status_code,
                                response.text,
                                api_key_env_name=config.api_key_env_name,
                                api_key_value=config.api_key,
                            ),
                        )
                    async for raw_line in response.aiter_lines():
                        line = str(raw_line or "").strip()
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            return
                        try:
                            body = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        choice = (body.get("choices") or [{}])[0]
                        delta = choice.get("delta") if isinstance(choice, dict) else {}
                        text_delta = ""
                        tool_call_delta = None
                        if isinstance(delta, dict):
                            text_delta = str(delta.get("content") or "")
                            raw_tool_calls = delta.get("tool_calls")
                            if isinstance(raw_tool_calls, list):
                                tool_call_delta = raw_tool_calls
                        finish_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
                        usage = _normalize_usage(body.get("usage"))
                        if text_delta or tool_call_delta is not None or usage is not None or finish_reason:
                            yield StreamChunk(
                                text_delta=text_delta,
                                tool_call_delta=tool_call_delta,
                                usage=usage,
                                finish_reason=str(finish_reason) if finish_reason else None,
                            )
        except httpx.ReadTimeout as exc:
            raise LLMError("idle_timeout", "LLM 流式响应中断") from exc
        except httpx.TimeoutException as exc:
            raise LLMError("timeout", "LLM 请求超时") from exc
        except httpx.HTTPError as exc:
            raise LLMError("http_error", "LLM 请求失败") from exc

    def request_json_completion_sync(
        self,
        *,
        messages: list[dict],
        timeout_seconds: int | float | None = None,
        temperature: float = 0.2,
        response_format: dict | None = None,
        model: str | None = None,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
        thinking: dict | None = None,
        use_json_response_format: bool = True,
    ) -> dict:
        config = self._resolved_config(model=model, timeout_seconds=timeout_seconds)
        payload = self._payload(
            config=config,
            messages=messages,
            temperature=temperature,
            response_format=response_format,
            tools=tools,
            tool_choice=tool_choice,
            thinking=thinking,
            use_json_response_format=use_json_response_format,
        )
        headers = self._headers(config)
        try:
            with httpx.Client(timeout=self._json_http_timeout(config), trust_env=config.trust_env) as client:
                response = client.post(config.chat_completions_url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise LLMError("timeout", "LLM 请求超时") from exc
        except httpx.HTTPError as exc:
            raise LLMError("http_error", "LLM 请求失败") from exc

        try:
            response_payload = response.json() if response.content else {}
        except ValueError:
            response_payload = {}
        if response.status_code >= 400:
            message = format_http_failure_message(
                response.status_code,
                response.text,
                api_key_env_name=config.api_key_env_name,
                api_key_value=config.api_key,
            )
            raise LLMError(f"http_{response.status_code}", str(message))

        choices = response_payload.get("choices") if isinstance(response_payload, dict) else None
        raw_text = ""
        if isinstance(choices, list) and choices:
            raw_text = str(((choices[0] or {}).get("message") or {}).get("content") or "")
        return extract_json_object(raw_text)
