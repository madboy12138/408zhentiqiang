from __future__ import annotations

from collections.abc import Callable
import inspect

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.services.tools.base import ToolSpec


_REGISTRY: dict[str, ToolSpec] = {}


def register_tool(
    *,
    name: str,
    schema: type[BaseModel],
    description: str,
    is_side_effect: bool = False,
    timeout_seconds: float | None = None,
) -> Callable[[Callable[..., dict]], Callable[..., dict]]:
    def decorator(execute: Callable[..., dict]) -> Callable[..., dict]:
        _REGISTRY[name] = ToolSpec(
            name=name,
            description=description,
            schema=schema,
            execute=execute,
            is_side_effect=bool(is_side_effect),
            timeout_seconds=timeout_seconds,
        )
        return execute

    return decorator


def lookup(name: str) -> ToolSpec | None:
    return _REGISTRY.get(str(name or "").strip())


def all_tools() -> list[ToolSpec]:
    return list(_REGISTRY.values())


def to_deepseek_tools() -> list[dict]:
    return [tool.to_deepseek_tool() for tool in all_tools()]


def _call_executor(tool: ToolSpec, available_kwargs: dict) -> dict:
    signature = inspect.signature(tool.execute)
    kwargs = {
        key: value
        for key, value in available_kwargs.items()
        if key in signature.parameters
    }
    return tool.execute(**kwargs)


def execute_tool(
    db: Session,
    *,
    name: str,
    caller_user_id: int,
    arguments: dict,
    emit_card_part=None,
    emit_card_patch=None,
    tool_context=None,
) -> dict:
    tool = lookup(name)
    if tool is None:
        raise KeyError(name)
    parsed = tool.schema.model_validate(arguments or {})
    return _call_executor(
        tool,
        {
            "db": db,
            "caller_user_id": caller_user_id,
            "arguments": parsed.model_dump(),
            "emit_card_part": emit_card_part,
            "emit_card_patch": emit_card_patch,
            "tool_context": tool_context,
        },
    )
