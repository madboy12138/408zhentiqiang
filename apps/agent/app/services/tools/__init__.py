from app.services.tools.base import ToolError, ToolSpec
from app.services.tools.registry import all_tools, execute_tool, lookup, register_tool, to_deepseek_tools

# Explicit imports register tools through decorators.
from app.services.tools import get_mastery_summary as _get_mastery_summary  # noqa: F401
from app.services.tools import get_today_plan as _get_today_plan  # noqa: F401

__all__ = [
    "ToolError",
    "ToolSpec",
    "all_tools",
    "execute_tool",
    "lookup",
    "register_tool",
    "to_deepseek_tools",
]
