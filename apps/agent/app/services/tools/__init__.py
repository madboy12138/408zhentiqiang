from app.services.tools.base import ToolContext, ToolContextState, ToolError, ToolSpec
from app.services.tools.registry import all_tools, execute_tool, lookup, register_tool, to_deepseek_tools

# Explicit imports register tools through decorators.
from app.services.tools import get_mastery_summary as _get_mastery_summary  # noqa: F401
from app.services.tools import get_today_plan as _get_today_plan  # noqa: F401
from app.services.tools import classify_ad_hoc_intent as _classify_ad_hoc_intent  # noqa: F401
from app.services.tools import fetch_concept_explanation as _fetch_concept_explanation  # noqa: F401
from app.services.tools import write_learning_activity as _write_learning_activity  # noqa: F401

__all__ = [
    "ToolError",
    "ToolContext",
    "ToolContextState",
    "ToolSpec",
    "all_tools",
    "execute_tool",
    "lookup",
    "register_tool",
    "to_deepseek_tools",
]
