from __future__ import annotations

import asyncio
import json

import httpx

from app.core.config import settings


class DeepSeekError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _extract_json_object(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise DeepSeekError("invalid_json", "DeepSeek 返回的内容不是合法 JSON") from exc
    if not isinstance(value, dict):
        raise DeepSeekError("invalid_json", "DeepSeek 返回的 JSON 根节点不是 object")
    return value


async def request_plan_json(*, messages: list[dict], timeout_seconds: int | None = None) -> dict:
    api_key = settings.deepseek_api_key.strip()
    if not api_key:
        raise DeepSeekError("missing_api_key", "DEEPSEEK_API_KEY 为空")

    base_url = settings.deepseek_base_url.rstrip("/")
    url = f"{base_url}/v1/chat/completions"
    attempts = int(settings.llm_plan_max_retries) + 1
    timeout = float(timeout_seconds or settings.llm_plan_timeout_seconds)
    payload = {
        "model": settings.deepseek_model,
        "messages": messages,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    last_error: Exception | None = None
    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(attempts):
            try:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                body = response.json()
                content = body["choices"][0]["message"]["content"]
                return _extract_json_object(str(content or ""))
            except httpx.TimeoutException as exc:
                last_error = exc
                error_code = "timeout"
            except httpx.HTTPStatusError as exc:
                last_error = exc
                error_code = f"http_{exc.response.status_code}"
            except (KeyError, TypeError, ValueError) as exc:
                raise DeepSeekError("invalid_json", "DeepSeek 响应结构不合法") from exc

            if attempt < attempts - 1:
                await asyncio.sleep(0.4 * (attempt + 1))

    if isinstance(last_error, httpx.TimeoutException):
        raise DeepSeekError("timeout", "DeepSeek 请求超时") from last_error
    raise DeepSeekError(error_code, "DeepSeek 请求失败") from last_error
