from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError


def validation_error_payload(error: Any) -> dict[str, Any]:
    if hasattr(error, "to_payload"):
        return error.to_payload()
    if not isinstance(error, ValidationError):
        return {"message": str(error)}
    return {
        "error_count": error.error_count(),
        "errors": error.errors(include_url=False),
    }


def build_repair_messages(
    *,
    messages: list[dict],
    invalid_arguments: dict,
    validation_error: Any,
) -> list[dict]:
    repair_payload = {
        "invalid_plan": invalid_arguments,
        "validation_error": validation_error_payload(validation_error),
        "repair_instruction": (
            "请修补上一次 submit_plan 的参数。保持原计划意图，只修正字段、数量、日期、"
            "题源和约束问题；必须再次调用 submit_plan。"
        ),
    }
    return [
        *messages,
        {
            "role": "assistant",
            "content": json.dumps({"tool_arguments": invalid_arguments}, ensure_ascii=False, default=str),
        },
        {
            "role": "user",
            "content": json.dumps(repair_payload, ensure_ascii=False, default=str),
        },
    ]
