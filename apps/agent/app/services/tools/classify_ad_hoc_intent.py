from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.core.config import AGENT_ROOT, settings
from app.services import deepseek
from app.services.syllabus_service import load_syllabus, valid_point_ids
from app.services.tools import ToolError, register_tool


class ClassifyAdHocIntentArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=500)


class IntentResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    intent_type: Literal[
        "learn_concept",
        "practice_topic",
        "watch_lecture",
        "switch_plan",
        "clarify_question",
        "off_topic",
        "out_of_scope",
    ]
    confidence: float = Field(..., ge=0.0, le=1.0)
    point_ids: list[str] = Field(default_factory=list)
    normalized_query: str | None = None
    out_of_scope: bool = False
    reason: str | None = Field(default=None, max_length=80)


def _prompt_body() -> str:
    raw = (Path(AGENT_ROOT) / "app" / "prompts" / "classify_intent.md").read_text(encoding="utf-8")
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) == 3:
            return parts[2].strip()
    return raw.strip()


def _render_prompt() -> str:
    syllabus_json = json.dumps(load_syllabus(), ensure_ascii=False, separators=(",", ":"))
    return _prompt_body().format(syllabus_json=syllabus_json)


def _run_classifier(query: str) -> dict:
    return asyncio.run(
        deepseek.chat_completion_json(
            messages=[
                {"role": "system", "content": _render_prompt()},
                {"role": "user", "content": query},
            ],
            timeout_seconds=int(settings.classify_intent_llm_timeout_seconds),
            temperature=0.1,
        )
    )


@register_tool(
    name="classify_ad_hoc_intent",
    schema=ClassifyAdHocIntentArgs,
    description="识别首页自由提问的学习意图，返回 intent_type、confidence 和匹配的 408 point_ids。",
    is_side_effect=True,
    timeout_seconds=float(settings.classify_intent_tool_timeout_seconds),
)
def execute(db: Session, *, caller_user_id: int, arguments: dict) -> dict:
    _ = (db, caller_user_id)
    args = ClassifyAdHocIntentArgs.model_validate(arguments)
    try:
        parsed = IntentResult.model_validate(_run_classifier(args.query))
    except ValidationError as exc:
        raise ToolError("invalid_intent_schema", "意图分类结果结构不合法") from exc
    except deepseek.DeepSeekError as exc:
        raise ToolError(exc.code, exc.message) from exc

    allowed = valid_point_ids()
    point_ids = [point_id for point_id in parsed.point_ids if point_id in allowed][:3]
    out_of_scope = bool(parsed.out_of_scope or parsed.intent_type == "out_of_scope")
    return {
        "intent_type": parsed.intent_type,
        "confidence": float(parsed.confidence),
        "point_ids": point_ids,
        "normalized_query": parsed.normalized_query,
        "out_of_scope": out_of_scope,
        "reason": parsed.reason,
    }
