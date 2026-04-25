from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select

from app.cards.self_assessment import SECTIONS
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import DiagnosticTest, SelfAssessment, StudyPlan, UserKnowledgeState, UserProfile
from app.prompts import load_prompt
from app.services.deepseek import DeepSeekError, ToolCall, request_tool_completion
from app.services.plan.repair import build_repair_messages


PLAN_GENERATION_FALLBACK_RATIONALE = "计划暂未生成完整。可以稍后重新生成计划。"
PLAN_VALIDATION_MESSAGE = "计划生成结果未通过校验，请点击重新生成。"
PLAN_TOOL_NAME = "submit_plan"
PLAN_TOOL_CHOICE = {"type": "function", "function": {"name": PLAN_TOOL_NAME}}
PLAN_THINKING_ENABLED = {"type": "enabled"}
PLAN_TOOL_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": PLAN_TOOL_NAME,
            "description": "提交 408 考研学习计划 JSON。",
            "parameters": {
                "type": "object",
                "required": ["rationale", "tasks"],
                "properties": {
                    "rationale": {"type": "string", "minLength": 1, "maxLength": 200},
                    "tasks": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": [
                                "date",
                                "section",
                                "task_type",
                                "title",
                                "estimated_minutes",
                                "point_ids",
                                "narrative",
                            ],
                            "properties": {
                                "date": {"type": "string", "format": "date"},
                                "section": {"type": "string", "enum": ["DS", "CO", "OS", "CN"]},
                                "task_type": {
                                    "type": "string",
                                    "enum": ["lecture", "practice", "review", "diagnostic", "mock_exam"],
                                },
                                "exam_code": {"type": ["string", "null"], "maxLength": 16},
                                "mock_exam_year": {
                                    "type": ["integer", "null"],
                                    "minimum": 2000,
                                    "maximum": 2100,
                                },
                                "title": {"type": "string", "minLength": 1, "maxLength": 120},
                                "estimated_minutes": {"type": "integer", "minimum": 5, "maximum": 180},
                                "point_ids": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "maxItems": 5,
                                },
                                "narrative": {"type": ["string", "null"], "maxLength": 240},
                            },
                            "additionalProperties": False,
                        },
                    },
                },
                "additionalProperties": False,
            },
        },
    }
]


class GeneratedPlanTask(BaseModel):
    model_config = ConfigDict(extra="ignore")

    date: date
    section: Literal["DS", "CO", "OS", "CN"]
    task_type: Literal["lecture", "practice", "review", "diagnostic", "mock_exam"]
    exam_code: str | None = Field(default=None, max_length=16)
    mock_exam_year: int | None = Field(default=None, ge=2000, le=2100)
    title: str = Field(min_length=1, max_length=120)
    estimated_minutes: int = Field(ge=5, le=180)
    point_ids: list[str] = Field(default_factory=list)
    narrative: str | None = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def mock_exam_requires_year(self) -> "GeneratedPlanTask":
        if self.task_type == "mock_exam" and self.mock_exam_year is None:
            raise ValueError("mock_exam task requires mock_exam_year")
        return self


class GeneratedPlan(BaseModel):
    model_config = ConfigDict(extra="ignore")

    rationale: str = Field(min_length=1, max_length=240)
    tasks: list[GeneratedPlanTask]

    @model_validator(mode="after")
    def validate_distribution(self) -> "GeneratedPlan":
        if not 5 <= len(self.tasks) <= 14:
            raise ValueError("tasks must contain 5 to 14 items")
        return self


class PlanGenerationOutcome(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: Literal["succeeded", "failed"]
    rationale: str
    tasks: list[GeneratedPlanTask] = Field(default_factory=list)
    request_json: dict
    response_json: dict | None = None
    error_code: str | None = None
    error_message: str | None = None


def _decimal_to_float(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


def _derive_signal_level(*, has_full_self_assessment: bool, has_diagnostic: bool) -> str:
    if has_diagnostic:
        return "high"
    return "medium" if has_full_self_assessment else "low"


def _load_plan_context_sync(*, user_id: int, diagnostic_test_id: str | None) -> dict:
    with SessionLocal() as db:
        self_assessments = db.scalars(select(SelfAssessment).where(SelfAssessment.user_id == user_id)).all()
        diagnostic = (
            db.get(DiagnosticTest, UUID(str(diagnostic_test_id))) if diagnostic_test_id else None
        )
        mastery = db.scalars(select(UserKnowledgeState).where(UserKnowledgeState.user_id == user_id)).all()
        profile = db.get(UserProfile, user_id)
        existing_plan_id = db.scalar(select(StudyPlan.id).where(StudyPlan.user_id == user_id).limit(1))
        covered_sections = {row.section for row in self_assessments}
        signal_level = _derive_signal_level(
            has_full_self_assessment=all(section in covered_sections for section in SECTIONS),
            has_diagnostic=diagnostic is not None,
        )
        return {
            "plan_signal_level": signal_level,
            "defaults": {
                "exam_code": "408",
                "target_exam_date": settings.default_exam_date.isoformat(),
                "daily_minutes_weekday": settings.default_daily_minutes_weekday,
                "daily_minutes_weekend": settings.default_daily_minutes_weekend,
                "phase": settings.default_study_phase,
            },
            "profile": {
                "daily_minutes_weekday": profile.daily_minutes_weekday if profile else None,
                "daily_minutes_weekend": profile.daily_minutes_weekend if profile else None,
                "learning_mode": profile.learning_mode if profile else None,
                "primary_subject": profile.primary_subject if profile else None,
                "exam_year": profile.exam_year if profile else None,
                "is_autopilot": bool(profile and profile.plan_autopilot_adopted_at),
            },
            "is_first_plan": existing_plan_id is None,
            "self_assessment": [
                {"section": row.section, "level": row.self_level, "notes": row.notes}
                for row in self_assessments
            ],
            "diagnostic": diagnostic.stats_json if diagnostic else {},
            "mastery": [
                {
                    "point_id": row.point_id,
                    "mastery_score": _decimal_to_float(row.mastery_score),
                    "confidence": _decimal_to_float(row.confidence),
                }
                for row in mastery
            ],
        }


def _build_messages(prompt_text: str, context: dict, valid_from: date) -> list[dict]:
    return [
        {"role": "system", "content": prompt_text},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "valid_from": valid_from.isoformat(),
                    "valid_to": (valid_from + timedelta(days=13)).isoformat(),
                    "context": context,
                },
                ensure_ascii=False,
            ),
        },
    ]


def _fallback_outcome(*, request_json: dict, code: str, message: str) -> PlanGenerationOutcome:
    return PlanGenerationOutcome(
        status="failed",
        rationale=PLAN_GENERATION_FALLBACK_RATIONALE,
        tasks=[],
        request_json=request_json,
        response_json=None,
        error_code=code,
        error_message=message,
    )


def _validated_tool_arguments(tool_call: ToolCall) -> dict:
    if tool_call.name != PLAN_TOOL_NAME:
        raise DeepSeekError("unexpected_tool_call", "DeepSeek 返回了不支持的计划生成 tool_call")
    return tool_call.arguments


async def _request_plan_tool(messages: list[dict], *, max_retries: int | None = None) -> dict:
    tool_call = await request_tool_completion(
        messages=messages,
        tools=PLAN_TOOL_SCHEMA,
        timeout_seconds=settings.llm_plan_timeout_seconds,
        temperature=0.2,
        max_retries=max_retries,
        model=settings.deepseek_generator_model,
        tool_choice=PLAN_TOOL_CHOICE,
        thinking=PLAN_THINKING_ENABLED,
    )
    return _validated_tool_arguments(tool_call)


async def _parse_with_repair(messages: list[dict]) -> tuple[GeneratedPlan, dict]:
    raw = await _request_plan_tool(messages)
    try:
        return GeneratedPlan.model_validate(raw), raw
    except ValidationError as exc:
        repair_messages = build_repair_messages(
            messages=messages,
            invalid_arguments=raw,
            validation_error=exc,
        )
        repaired_raw = await _request_plan_tool(repair_messages, max_retries=0)
        return GeneratedPlan.model_validate(repaired_raw), {
            "initial": raw,
            "repair": repaired_raw,
            "repaired": True,
        }


async def generate_plan_preview(
    *,
    user_id: int,
    diagnostic_test_id: str | None,
    valid_from: date | None = None,
) -> PlanGenerationOutcome:
    start_date = valid_from or date.today()
    prompt_meta, prompt_text = load_prompt("plan_generate.md")
    context = await asyncio.to_thread(_load_plan_context_sync, user_id=user_id, diagnostic_test_id=diagnostic_test_id)
    request_json = {
        "prompt_version": prompt_meta.get("version") or settings.llm_plan_prompt_version,
        "model": settings.deepseek_generator_model,
        "tool_calling": True,
        "thinking": PLAN_THINKING_ENABLED,
        "valid_from": start_date.isoformat(),
        "valid_to": (start_date + timedelta(days=13)).isoformat(),
        "context": context,
    }
    messages = _build_messages(prompt_text, context, start_date)

    if settings.agent_force_action_error == "llm_plan":
        return _fallback_outcome(
            request_json=request_json,
            code="plan_validation_failed",
            message=PLAN_VALIDATION_MESSAGE,
        )

    try:
        parsed, raw = await _parse_with_repair(messages)
    except DeepSeekError as exc:
        return _fallback_outcome(request_json=request_json, code=exc.code, message=exc.message)
    except ValidationError:
        return _fallback_outcome(
            request_json=request_json,
            code="plan_validation_failed",
            message=PLAN_VALIDATION_MESSAGE,
        )

    return PlanGenerationOutcome(
        status="succeeded",
        rationale=parsed.rationale,
        tasks=parsed.tasks,
        request_json=request_json,
        response_json=raw,
    )
