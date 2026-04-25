from __future__ import annotations

from typing import Any

from app.core.config import settings


FALSE_VALUES = {"0", "false", "no", "off"}


def bool_flag(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() not in FALSE_VALUES
    return bool(value)


def agent_runtime_v2_enabled() -> bool:
    return bool_flag(settings.agent_runtime_v2_enabled)
