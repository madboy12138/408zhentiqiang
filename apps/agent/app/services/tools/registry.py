from __future__ import annotations

from collections.abc import Callable

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.services.tools.base import ToolSpec


_REGISTRY: dict[str, ToolSpec] = {}


def register_tool(
    *,
    name: str,
    schema: type[BaseModel],
    description: str,
) -> Callable[[Callable[..., dict]], Callable[..., dict]]:
    def decorator(execute: Callable[..., dict]) -> Callable[..., dict]:
        _REGISTRY[name] = ToolSpec(
            name=name,
            description=description,
            schema=schema,
            execute=execute,
        )
        return execute

    return decorator


def lookup(name: str) -> ToolSpec | None:
    return _REGISTRY.get(str(name or "").strip())


def all_tools() -> list[ToolSpec]:
    return list(_REGISTRY.values())


def to_deepseek_tools() -> list[dict]:
    return [tool.to_deepseek_tool() for tool in all_tools()]


def execute_tool(db: Session, *, name: str, caller_user_id: int, arguments: dict) -> dict:
    tool = lookup(name)
    if tool is None:
        raise KeyError(name)
    parsed = tool.schema.model_validate(arguments or {})
    return tool.execute(db, caller_user_id=caller_user_id, arguments=parsed.model_dump())
