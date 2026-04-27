from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services import deepseek


JSON_METHODS = {"chat_completion_json", "request_json_completion", "request_plan_json"}
TOOL_METHODS = {"chat_completion_tool", "request_tool_completion"}
STREAM_METHODS = {"stream_chat_completion"}
SUPPORTED_METHODS = JSON_METHODS | TOOL_METHODS | STREAM_METHODS


@dataclass(frozen=True)
class LlmScript:
    name: str
    steps: list[dict[str, Any]]
    path: Path | None = None
    description: str = ""


def load_llm_script(path: str | Path) -> LlmScript:
    script_path = Path(path)
    raw = json.loads(script_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        name = script_path.stem
        description = ""
        steps = raw
    elif isinstance(raw, dict):
        name = str(raw.get("name") or script_path.stem)
        description = str(raw.get("description") or "")
        steps = raw.get("steps")
    else:
        raise AssertionError(f"LLM script {script_path} must be a JSON object or array")

    if not isinstance(steps, list) or not steps:
        raise AssertionError(f"LLM script {script_path} must contain a non-empty steps array")
    _validate_steps(steps, script_path=script_path)
    return LlmScript(name=name, description=description, steps=steps, path=script_path)


class ScriptedLLM:
    """Deterministic test double for the DeepSeek boundary.

    The fake consumes one scripted step per LLM call and records the call kwargs
    for assertions. It is intentionally small: business tests should assert
    state, tool calls, and database effects around this boundary.
    """

    def __init__(self, script: LlmScript | dict[str, Any] | list[dict[str, Any]], *, name: str | None = None) -> None:
        if isinstance(script, LlmScript):
            self.name = script.name
            self.steps = copy.deepcopy(script.steps)
        elif isinstance(script, dict):
            self.name = str(name or script.get("name") or "inline")
            raw_steps = script.get("steps")
            if not isinstance(raw_steps, list):
                raise AssertionError("Inline LLM script must contain a steps array")
            _validate_steps(raw_steps)
            self.steps = copy.deepcopy(raw_steps)
        elif isinstance(script, list):
            self.name = str(name or "inline")
            _validate_steps(script)
            self.steps = copy.deepcopy(script)
        else:
            raise TypeError("script must be an LlmScript, dict, or list")

        self.calls: list[dict[str, Any]] = []
        self._index = 0

    @classmethod
    def from_file(cls, path: str | Path) -> "ScriptedLLM":
        return cls(load_llm_script(path))

    @classmethod
    def from_steps(cls, *steps: dict[str, Any], name: str = "inline") -> "ScriptedLLM":
        return cls(list(steps), name=name)

    @property
    def consumed_count(self) -> int:
        return self._index

    @property
    def remaining_count(self) -> int:
        return len(self.steps) - self._index

    def assert_all_used(self) -> None:
        if self.remaining_count:
            next_step = self.steps[self._index]
            raise AssertionError(
                f"LLM script {self.name!r} has {self.remaining_count} unused step(s); "
                f"next step is {next_step.get('id') or self._index!r}"
            )

    def patch_deepseek(self, monkeypatch, target_module=deepseek) -> None:
        monkeypatch.setattr(target_module, "chat_completion_json", self.chat_completion_json)
        monkeypatch.setattr(target_module, "request_json_completion", self.request_json_completion)
        monkeypatch.setattr(target_module, "request_plan_json", self.request_plan_json)
        monkeypatch.setattr(target_module, "chat_completion_tool", self.chat_completion_tool)
        monkeypatch.setattr(target_module, "request_tool_completion", self.request_tool_completion)
        monkeypatch.setattr(target_module, "stream_chat_completion", self.stream_chat_completion)

    async def chat_completion_json(self, **kwargs) -> dict[str, Any]:
        step = self._consume("chat_completion_json", kwargs)
        return copy.deepcopy(step["response"]["json"])

    async def request_json_completion(self, **kwargs) -> dict[str, Any]:
        step = self._consume("request_json_completion", kwargs)
        return copy.deepcopy(step["response"]["json"])

    async def request_plan_json(self, **kwargs) -> dict[str, Any]:
        step = self._consume("request_plan_json", kwargs)
        return copy.deepcopy(step["response"]["json"])

    async def chat_completion_tool(self, **kwargs) -> deepseek.ToolCall:
        step = self._consume("chat_completion_tool", kwargs)
        return _tool_call_from_step(step)

    async def request_tool_completion(self, **kwargs) -> deepseek.ToolCall:
        step = self._consume("request_tool_completion", kwargs)
        return _tool_call_from_step(step)

    async def stream_chat_completion(self, **kwargs):
        step = self._consume("stream_chat_completion", kwargs)
        for chunk in step["response"]["stream"]:
            yield deepseek.StreamChunk(
                text_delta=str(chunk.get("text_delta") or ""),
                tool_call_delta=copy.deepcopy(chunk.get("tool_call_delta")),
                usage=copy.deepcopy(chunk.get("usage")),
                finish_reason=str(chunk["finish_reason"]) if chunk.get("finish_reason") else None,
            )

    def _consume(self, method: str, kwargs: dict[str, Any]) -> dict[str, Any]:
        if self._index >= len(self.steps):
            raise AssertionError(f"LLM script {self.name!r} has no step left for {method}")

        step = self.steps[self._index]
        expected_method = step["method"]
        step_id = step.get("id") or self._index
        if expected_method != method:
            raise AssertionError(
                f"LLM script {self.name!r} step {step_id!r} expected {expected_method}, got {method}"
            )

        self._index += 1
        self.calls.append(
            {
                "index": self._index - 1,
                "id": step.get("id"),
                "method": method,
                "kwargs": _safe_copy(kwargs),
            }
        )
        _assert_expectations(step.get("expect") or {}, kwargs, script_name=self.name, step_id=step_id)
        return step


def _validate_steps(steps: list[dict[str, Any]], *, script_path: Path | None = None) -> None:
    prefix = f"LLM script {script_path} " if script_path else "LLM script "
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise AssertionError(f"{prefix}step {index} must be an object")
        method = step.get("method")
        if method not in SUPPORTED_METHODS:
            raise AssertionError(f"{prefix}step {index} has unsupported method {method!r}")
        response = step.get("response")
        if not isinstance(response, dict):
            raise AssertionError(f"{prefix}step {index} must contain a response object")
        if method in JSON_METHODS and not isinstance(response.get("json"), dict):
            raise AssertionError(f"{prefix}step {index} response.json must be an object")
        if method in TOOL_METHODS:
            _validate_tool_call(response.get("tool_call"), prefix=prefix, index=index)
        if method in STREAM_METHODS and not isinstance(response.get("stream"), list):
            raise AssertionError(f"{prefix}step {index} response.stream must be an array")
        expect = step.get("expect")
        if expect is not None and not isinstance(expect, dict):
            raise AssertionError(f"{prefix}step {index} expect must be an object")


def _validate_tool_call(value: Any, *, prefix: str, index: int) -> None:
    if not isinstance(value, dict):
        raise AssertionError(f"{prefix}step {index} response.tool_call must be an object")
    if not str(value.get("name") or "").strip():
        raise AssertionError(f"{prefix}step {index} response.tool_call.name is required")
    if not isinstance(value.get("arguments"), dict):
        raise AssertionError(f"{prefix}step {index} response.tool_call.arguments must be an object")


def _tool_call_from_step(step: dict[str, Any]) -> deepseek.ToolCall:
    raw = step["response"]["tool_call"]
    return deepseek.ToolCall(
        name=str(raw["name"]),
        arguments=copy.deepcopy(raw["arguments"]),
        id=str(raw["id"]) if raw.get("id") else None,
    )


def _assert_expectations(expect: dict[str, Any], kwargs: dict[str, Any], *, script_name: str, step_id: str | int) -> None:
    if "model" in expect:
        _assert_equal(kwargs.get("model"), expect["model"], script_name, step_id, "model")
    if "temperature" in expect:
        _assert_equal(kwargs.get("temperature"), expect["temperature"], script_name, step_id, "temperature")
    if "tool_choice" in expect:
        _assert_equal(kwargs.get("tool_choice"), expect["tool_choice"], script_name, step_id, "tool_choice")

    for key, expected in (expect.get("kwargs") or {}).items():
        _assert_equal(kwargs.get(key), expected, script_name, step_id, f"kwargs.{key}")

    messages_text = _messages_text(kwargs.get("messages"))
    for needle in _as_list(expect.get("message_contains")):
        if needle not in messages_text:
            raise AssertionError(f"LLM script {script_name!r} step {step_id!r} expected messages to contain {needle!r}")

    last_message_text = _last_message_text(kwargs.get("messages"))
    for needle in _as_list(expect.get("last_message_contains")):
        if needle not in last_message_text:
            raise AssertionError(
                f"LLM script {script_name!r} step {step_id!r} expected last message to contain {needle!r}"
            )

    tool_names = _tool_names(kwargs.get("tools"))
    for tool_name in _as_list(expect.get("tools_include")):
        if tool_name not in tool_names:
            raise AssertionError(
                f"LLM script {script_name!r} step {step_id!r} expected tools to include {tool_name!r}; "
                f"got {tool_names!r}"
            )


def _assert_equal(actual: Any, expected: Any, script_name: str, step_id: str | int, field: str) -> None:
    if actual != expected:
        raise AssertionError(
            f"LLM script {script_name!r} step {step_id!r} expected {field}={expected!r}, got {actual!r}"
        )


def _messages_text(messages: Any) -> str:
    if not isinstance(messages, list):
        return ""
    return "\n".join(_message_content(message) for message in messages)


def _last_message_text(messages: Any) -> str:
    if not isinstance(messages, list) or not messages:
        return ""
    return _message_content(messages[-1])


def _message_content(message: Any) -> str:
    if not isinstance(message, dict):
        return str(message or "")
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict):
                parts.append(str(part.get("text") or part.get("content") or ""))
            else:
                parts.append(str(part or ""))
        return "\n".join(parts)
    return str(content or "")


def _tool_names(tools: Any) -> list[str]:
    if not isinstance(tools, list):
        return []
    names: list[str] = []
    for tool in tools:
        function = tool.get("function") if isinstance(tool, dict) else None
        if isinstance(function, dict) and function.get("name"):
            names.append(str(function["name"]))
    return names


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def _safe_copy(value: Any) -> Any:
    try:
        return copy.deepcopy(value)
    except Exception:
        return repr(value)
