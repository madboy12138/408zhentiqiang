from __future__ import annotations

import asyncio
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select

from app.cards.self_assessment import SECTIONS
from app.core.config import AGENT_GENERATOR_TASK, llm_task_model, settings
from app.core.time import now_utc
from app.db.session import SessionLocal
from app.models import DiagnosticTest, SelfAssessment, StudyPlan, UserKnowledgeState, UserProfile
from app.prompts import load_prompt
from app.services.deepseek import DeepSeekError, ToolCall, request_tool_completion
from app.services.plan.arc import default_learning_mode_for_phase, get_exam_date, natural_week_window
from app.services.plan.phases import PlanPhase, is_foundation_cold_start, phase_for_days_until_exam
from app.services.plan.repair import build_repair_messages
from app.services.syllabus_service import valid_point_ids


PLAN_GENERATION_FALLBACK_RATIONALE = "计划暂未生成完整。可以稍后重新生成计划。"
PLAN_VALIDATION_MESSAGE = "计划生成结果未通过校验，请点击重新生成。"
PLAN_TOOL_NAME = "submit_plan"
LONG_TERM_OUTLINE_TOOL_NAME = "submit_long_term_outline"
PLAN_TOOL_CHOICE = {"type": "function", "function": {"name": PLAN_TOOL_NAME}}
LONG_TERM_OUTLINE_TOOL_CHOICE = {"type": "function", "function": {"name": LONG_TERM_OUTLINE_TOOL_NAME}}
PLAN_THINKING_DISABLED = {"type": "disabled"}
PLAN_USER_MESSAGES = {
    "http_400": "计划生成模型配置不兼容，请检查 LLM 模型配置后重新生成。",
    "timeout": "计划生成超时，请稍后重新生成。",
    "missing_tool_call": "计划生成结果不完整，请点击重新生成。",
    "model_tool_calling_unsupported": "当前计划生成模型不支持工具调用，请联系管理员检查 LLM 配置。",
    "missing_api_key": "计划生成暂不可用，请联系管理员检查 LLM API Key 配置。",
    "invalid_json": "计划生成结果不完整，请点击重新生成。",
    "unexpected_tool_call": "计划生成结果不完整，请点击重新生成。",
    "plan_validation_failed": PLAN_VALIDATION_MESSAGE,
}
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")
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
                        "minItems": 5,
                        "maxItems": 14,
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
LONG_TERM_OUTLINE_TOOL_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": LONG_TERM_OUTLINE_TOOL_NAME,
            "description": "提交 408 考研长期三阶段路径 outline JSON。",
            "parameters": {
                "type": "object",
                "required": ["rationale", "phases"],
                "properties": {
                    "rationale": {"type": "string", "minLength": 1, "maxLength": 200},
                    "phases": {
                        "type": "array",
                        "minItems": 3,
                        "maxItems": 3,
                        "items": {
                            "type": "object",
                            "required": [
                                "phase_id",
                                "phase_name",
                                "start_date",
                                "end_date",
                                "primary_subjects",
                                "goals",
                                "key_milestones",
                            ],
                            "properties": {
                                "phase_id": {
                                    "type": "string",
                                    "enum": ["foundation", "intensive", "sprint"],
                                },
                                "phase_name": {
                                    "type": "string",
                                    "enum": ["基础期", "强化期", "冲刺期"],
                                },
                                "start_date": {"type": "string", "format": "date"},
                                "end_date": {"type": "string", "format": "date"},
                                "primary_subjects": {
                                    "type": "array",
                                    "minItems": 1,
                                    "maxItems": 4,
                                    "items": {"type": "string", "enum": ["DS", "OS", "CN", "CO"]},
                                },
                                "goals": {
                                    "type": "array",
                                    "minItems": 3,
                                    "maxItems": 5,
                                    "items": {"type": "string", "minLength": 1, "maxLength": 30},
                                },
                                "key_milestones": {
                                    "type": "array",
                                    "minItems": 1,
                                    "maxItems": 3,
                                    "items": {"type": "string", "minLength": 1, "maxLength": 60},
                                },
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
    point_ids: list[str] = Field(default_factory=list, max_length=5)
    narrative: str | None = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def validate_task_shape(self) -> "GeneratedPlanTask":
        if self.task_type == "mock_exam" and self.mock_exam_year is None:
            raise ValueError("mock_exam task requires mock_exam_year")
        if self.task_type != "mock_exam" and not self.point_ids:
            raise ValueError("non mock_exam task requires at least one point_id")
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


class GeneratedLongTermPhase(BaseModel):
    model_config = ConfigDict(extra="ignore")

    phase_id: Literal["foundation", "intensive", "sprint"]
    phase_name: str = Field(min_length=1, max_length=16)
    start_date: date
    end_date: date
    primary_subjects: list[Literal["DS", "OS", "CN", "CO"]] = Field(min_length=1, max_length=4)
    goals: list[str] = Field(min_length=3, max_length=5)
    key_milestones: list[str] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def validate_phase_shape(self) -> "GeneratedLongTermPhase":
        expected_names = {
            "foundation": "基础期",
            "intensive": "强化期",
            "sprint": "冲刺期",
        }
        if self.phase_name != expected_names[self.phase_id]:
            raise ValueError("phase_name must match phase_id")
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date")
        if len(set(self.primary_subjects)) != len(self.primary_subjects):
            raise ValueError("primary_subjects must not contain duplicates")
        for goal in self.goals:
            if len(str(goal)) > 30:
                raise ValueError("goal must be at most 30 chars")
        for milestone in self.key_milestones:
            if len(str(milestone)) > 60:
                raise ValueError("key_milestone must be at most 60 chars")
        return self


class GeneratedLongTermOutline(BaseModel):
    model_config = ConfigDict(extra="ignore")

    rationale: str = Field(min_length=1, max_length=200)
    phases: list[GeneratedLongTermPhase] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def validate_phase_order(self) -> "GeneratedLongTermOutline":
        expected = ["foundation", "intensive", "sprint"]
        actual = [phase.phase_id for phase in self.phases]
        if actual != expected:
            raise ValueError("phases must be ordered foundation/intensive/sprint")
        return self


class LongTermOutlineOutcome(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: Literal["succeeded", "failed"]
    rationale: str
    phases: list[GeneratedLongTermPhase] = Field(default_factory=list)
    request_json: dict
    response_json: dict | None = None
    error_code: str | None = None
    error_message: str | None = None


class PlanApplicationValidationError(ValueError):
    def __init__(self, message: str, *, errors: list[dict]) -> None:
        super().__init__(message)
        self.errors = errors

    def to_payload(self) -> dict:
        return {"message": str(self), "errors": self.errors}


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


def _phase_from_context(context: dict, *, valid_from: date) -> PlanPhase:
    profile = context.get("profile") if isinstance(context.get("profile"), dict) else {}
    exam_year = profile.get("exam_year")
    if exam_year:
        return phase_for_days_until_exam((get_exam_date(int(exam_year)) - valid_from).days)
    default_phase = (context.get("defaults") or {}).get("phase")
    if default_phase in {"foundation", "intensive", "sprint"}:
        return default_phase
    return "foundation"


def _with_plan_rules(context: dict, *, requested_date: date, valid_from: date, valid_to: date) -> dict:
    profile = context.get("profile") if isinstance(context.get("profile"), dict) else {}
    defaults = context.get("defaults") if isinstance(context.get("defaults"), dict) else {}
    phase = _phase_from_context(context, valid_from=valid_from)
    days_since_plan_start = 0 if context.get("is_first_plan") else None
    learning_mode = profile.get("learning_mode") or default_learning_mode_for_phase(phase)
    weekday_minutes = profile.get("daily_minutes_weekday") or defaults.get("daily_minutes_weekday")
    weekend_minutes = profile.get("daily_minutes_weekend") or defaults.get("daily_minutes_weekend")
    enriched = dict(context)
    enriched["plan_rules"] = {
        "phase": phase,
        "learning_mode": learning_mode,
        "primary_subject": profile.get("primary_subject"),
        "is_cold_start": is_foundation_cold_start(
            phase=phase,
            days_since_plan_start=days_since_plan_start,
        ),
        "requested_date": requested_date.isoformat(),
        "valid_from": valid_from.isoformat(),
        "valid_to": valid_to.isoformat(),
        "daily_minutes_weekday": int(weekday_minutes or settings.default_daily_minutes_weekday),
        "daily_minutes_weekend": int(weekend_minutes or settings.default_daily_minutes_weekend),
        "target_tasks_min": 7,
        "target_tasks_max": 12,
    }
    return enriched


def _build_messages(prompt_text: str, context: dict, valid_from: date, valid_to: date) -> list[dict]:
    return [
        {"role": "system", "content": prompt_text},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "valid_from": valid_from.isoformat(),
                    "valid_to": valid_to.isoformat(),
                    "context": context,
                },
                ensure_ascii=False,
            ),
        },
    ]


def _fallback_outcome(*, request_json: dict, code: str, message: str) -> PlanGenerationOutcome:
    user_message = PLAN_USER_MESSAGES.get(code) or "计划生成失败，请稍后重新生成。"
    return PlanGenerationOutcome(
        status="failed",
        rationale=PLAN_GENERATION_FALLBACK_RATIONALE,
        tasks=[],
        request_json=request_json,
        response_json=None,
        error_code=code,
        error_message=user_message,
    )


def _fallback_long_term_outline_outcome(*, request_json: dict, code: str, message: str) -> LongTermOutlineOutcome:
    user_message = PLAN_USER_MESSAGES.get(code) or "计划生成失败，请稍后重新生成。"
    return LongTermOutlineOutcome(
        status="failed",
        rationale=PLAN_GENERATION_FALLBACK_RATIONALE,
        phases=[],
        request_json=request_json,
        response_json=None,
        error_code=code,
        error_message=user_message,
    )


def _phase_window_payload(*, phase_id: str, phase_name: str, start_date: date, end_date: date) -> dict:
    return {
        "phase_id": phase_id,
        "phase_name": phase_name,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }


def _long_term_phase_windows(*, valid_from: date, exam_date: date) -> list[dict]:
    total_days = max(1, (exam_date - valid_from).days + 1)
    if total_days <= 3:
        foundation_days = 1
        intensive_days = 1 if total_days >= 2 else 0
        sprint_days = max(0, total_days - foundation_days - intensive_days)
    else:
        sprint_days = min(total_days - 2, max(30, round(total_days * 0.10)))
        remaining = total_days - sprint_days
        foundation_days = max(1, round(remaining * 2 / 3))
        intensive_days = max(1, remaining - foundation_days)
        if foundation_days + intensive_days + sprint_days > total_days:
            foundation_days = max(1, total_days - intensive_days - sprint_days)
        if foundation_days + intensive_days + sprint_days < total_days:
            intensive_days += total_days - foundation_days - intensive_days - sprint_days

    foundation_start = valid_from
    foundation_end = foundation_start + timedelta(days=foundation_days - 1)
    intensive_start = foundation_end + timedelta(days=1)
    intensive_end = intensive_start + timedelta(days=max(0, intensive_days - 1))
    sprint_start = intensive_end + timedelta(days=1)
    sprint_end = exam_date
    return [
        _phase_window_payload(
            phase_id="foundation",
            phase_name="基础期",
            start_date=foundation_start,
            end_date=foundation_end,
        ),
        _phase_window_payload(
            phase_id="intensive",
            phase_name="强化期",
            start_date=intensive_start,
            end_date=intensive_end,
        ),
        _phase_window_payload(
            phase_id="sprint",
            phase_name="冲刺期",
            start_date=sprint_start,
            end_date=sprint_end,
        ),
    ]


def _validate_long_term_application_rules(
    outline: GeneratedLongTermOutline,
    *,
    phase_windows: list[dict],
) -> None:
    errors: list[dict] = []
    for index, phase in enumerate(outline.phases):
        expected = phase_windows[index]
        if phase.phase_id != expected["phase_id"]:
            _append_application_error(
                errors,
                loc=("phases", index, "phase_id"),
                message="phase_id must match phase_windows order",
            )
        if phase.phase_name != expected["phase_name"]:
            _append_application_error(
                errors,
                loc=("phases", index, "phase_name"),
                message="phase_name must match phase_windows",
            )
        if phase.start_date.isoformat() != expected["start_date"] or phase.end_date.isoformat() != expected["end_date"]:
            _append_application_error(
                errors,
                loc=("phases", index, "date_range"),
                message="phase dates must match phase_windows",
            )

    for previous, current in zip(outline.phases, outline.phases[1:], strict=False):
        expected_start = previous.end_date + timedelta(days=1)
        if current.start_date != expected_start:
            _append_application_error(
                errors,
                loc=("phases", current.phase_id, "start_date"),
                message="phase dates must be contiguous and monotonic",
            )

    sprint = outline.phases[-1]
    sprint_days = (sprint.end_date - sprint.start_date).days + 1
    total_days = (
        date.fromisoformat(phase_windows[-1]["end_date"]) - date.fromisoformat(phase_windows[0]["start_date"])
    ).days + 1
    if total_days >= 30 and sprint_days < 30:
        _append_application_error(
            errors,
            loc=("phases", "sprint", "date_range"),
            message="sprint phase must contain at least 30 days",
        )

    if errors:
        raise PlanApplicationValidationError("long term outline application rules failed", errors=errors)


def _available_minutes_for_date(day: date, context: dict) -> int:
    rules = context.get("plan_rules") if isinstance(context.get("plan_rules"), dict) else {}
    if day.weekday() >= 5:
        return int(rules.get("daily_minutes_weekend") or settings.default_daily_minutes_weekend)
    return int(rules.get("daily_minutes_weekday") or settings.default_daily_minutes_weekday)


def _append_application_error(errors: list[dict], *, loc: tuple, message: str) -> None:
    errors.append({"loc": loc, "message": message})


def _validate_plan_application_rules(
    plan: GeneratedPlan,
    *,
    context: dict,
    min_tasks: int,
) -> None:
    errors: list[dict] = []
    rules = context.get("plan_rules") if isinstance(context.get("plan_rules"), dict) else {}
    valid_from = date.fromisoformat(str(rules["valid_from"])) if rules.get("valid_from") else None
    valid_to = date.fromisoformat(str(rules["valid_to"])) if rules.get("valid_to") else None
    if len(plan.tasks) < min_tasks:
        _append_application_error(
            errors,
            loc=("tasks",),
            message=f"tasks must contain at least {min_tasks} items for this week",
        )

    tasks_by_date: dict[date, list[GeneratedPlanTask]] = defaultdict(list)
    allowed_point_ids = valid_point_ids()
    for task in plan.tasks:
        tasks_by_date[task.date].append(task)
        if (valid_from is not None and task.date < valid_from) or (
            valid_to is not None and task.date > valid_to
        ):
            _append_application_error(
                errors,
                loc=("tasks", task.date.isoformat()),
                message="task date must stay inside valid_from and valid_to",
            )
        if task.estimated_minutes < 20:
            _append_application_error(
                errors,
                loc=("tasks", task.date.isoformat(), task.title),
                message="estimated_minutes must be at least 20",
            )
        if task.task_type != "mock_exam" and task.estimated_minutes > 120:
            _append_application_error(
                errors,
                loc=("tasks", task.date.isoformat(), task.title),
                message=f"{task.task_type} estimated_minutes must be at most 120",
            )
        if task.task_type != "mock_exam":
            if not task.point_ids:
                _append_application_error(
                    errors,
                    loc=("tasks", task.date.isoformat(), task.title, "point_ids"),
                    message="non mock_exam task requires at least one point_id",
                )
            unknown_point_ids = [point_id for point_id in task.point_ids if point_id not in allowed_point_ids]
            if unknown_point_ids:
                _append_application_error(
                    errors,
                    loc=("tasks", task.date.isoformat(), task.title, "point_ids"),
                    message=f"point_ids must exist in syllabus: {', '.join(unknown_point_ids[:5])}",
                )

    for day, items in tasks_by_date.items():
        if len(items) > 4:
            _append_application_error(errors, loc=("tasks", day.isoformat()), message="one day has more than 4 tasks")
        section_counts = Counter(item.section for item in items)
        type_counts = Counter(item.task_type for item in items)
        if any(count > 2 for count in section_counts.values()):
            _append_application_error(
                errors,
                loc=("tasks", day.isoformat(), "section"),
                message="one day has more than 2 tasks in the same section",
            )
        if any(count > 3 for count in type_counts.values()):
            _append_application_error(
                errors,
                loc=("tasks", day.isoformat(), "task_type"),
                message="one day has more than 3 tasks of the same task_type",
            )
        total_minutes = sum(item.estimated_minutes for item in items)
        daily_limit = min(int(_available_minutes_for_date(day, context) * 1.3), 480)
        if total_minutes > daily_limit:
            _append_application_error(
                errors,
                loc=("tasks", day.isoformat(), "estimated_minutes"),
                message=f"one day total minutes {total_minutes} exceeds limit {daily_limit}",
            )

    is_cold_start = bool(rules.get("is_cold_start"))
    review_count = sum(1 for task in plan.tasks if task.task_type == "review")
    if is_cold_start and review_count:
        _append_application_error(errors, loc=("tasks", "review"), message="cold start foundation week must not include review")
    if not is_cold_start and len(plan.tasks) <= 10 and review_count < 1:
        _append_application_error(errors, loc=("tasks", "review"), message="small week must include at least 1 review task")

    if errors:
        raise PlanApplicationValidationError("plan application rules failed", errors=errors)


def _validated_tool_arguments(tool_call: ToolCall) -> dict:
    if tool_call.name != PLAN_TOOL_NAME:
        raise DeepSeekError("unexpected_tool_call", "LLM 返回了不支持的计划生成 tool_call")
    return tool_call.arguments


def _validated_long_term_outline_tool_arguments(tool_call: ToolCall) -> dict:
    if tool_call.name != LONG_TERM_OUTLINE_TOOL_NAME:
        raise DeepSeekError("unexpected_tool_call", "LLM 返回了不支持的长期计划 tool_call")
    return tool_call.arguments


async def _request_plan_tool(messages: list[dict], *, max_retries: int | None = None) -> dict:
    model = llm_task_model(AGENT_GENERATOR_TASK)
    effective_max_retries = max_retries
    if effective_max_retries is None:
        effective_max_retries = max(1, int(settings.llm_plan_max_retries))
    tool_call = await request_tool_completion(
        messages=messages,
        tools=PLAN_TOOL_SCHEMA,
        timeout_seconds=settings.llm_plan_timeout_seconds,
        temperature=0.2,
        max_retries=effective_max_retries,
        model=model,
        tool_choice=PLAN_TOOL_CHOICE,
        thinking=PLAN_THINKING_DISABLED,
        task=AGENT_GENERATOR_TASK,
    )
    return _validated_tool_arguments(tool_call)


async def _request_long_term_outline_tool(messages: list[dict], *, max_retries: int | None = None) -> dict:
    model = llm_task_model(AGENT_GENERATOR_TASK)
    effective_max_retries = max_retries
    if effective_max_retries is None:
        effective_max_retries = max(1, int(settings.llm_plan_max_retries))
    tool_call = await request_tool_completion(
        messages=messages,
        tools=LONG_TERM_OUTLINE_TOOL_SCHEMA,
        timeout_seconds=settings.llm_plan_timeout_seconds,
        temperature=0.2,
        max_retries=effective_max_retries,
        model=model,
        tool_choice=LONG_TERM_OUTLINE_TOOL_CHOICE,
        thinking=PLAN_THINKING_DISABLED,
        task=AGENT_GENERATOR_TASK,
    )
    return _validated_long_term_outline_tool_arguments(tool_call)


def _parse_and_validate_arguments(raw: dict, *, context: dict, min_tasks: int) -> GeneratedPlan:
    parsed = GeneratedPlan.model_validate(raw)
    _validate_plan_application_rules(parsed, context=context, min_tasks=min_tasks)
    return parsed


def _parse_and_validate_long_term_outline_arguments(
    raw: dict,
    *,
    phase_windows: list[dict],
) -> GeneratedLongTermOutline:
    parsed = GeneratedLongTermOutline.model_validate(raw)
    _validate_long_term_application_rules(parsed, phase_windows=phase_windows)
    return parsed


async def _parse_with_repair(messages: list[dict], *, context: dict, min_tasks: int) -> tuple[GeneratedPlan, dict]:
    """Generate weekly plan with up to two repair rounds.

    LLM 输出 weekly plan 在 daily_limit / review 等约束上偶发不稳定；
    多给一次 repair 机会能显著降低 plan_validation_failed 兜底比例，
    走 walkthrough 时主路径更稳。"""

    raw = await _request_plan_tool(messages)
    try:
        return _parse_and_validate_arguments(raw, context=context, min_tasks=min_tasks), raw
    except (ValidationError, PlanApplicationValidationError) as first_error:
        repair_messages = build_repair_messages(
            messages=messages,
            invalid_arguments=raw,
            validation_error=first_error,
        )
    repair1_raw = await _request_plan_tool(repair_messages)
    try:
        return _parse_and_validate_arguments(repair1_raw, context=context, min_tasks=min_tasks), {
            "initial": raw,
            "repair": repair1_raw,
            "repaired": True,
        }
    except (ValidationError, PlanApplicationValidationError) as second_error:
        repair_messages2 = build_repair_messages(
            messages=messages,
            invalid_arguments=repair1_raw,
            validation_error=second_error,
        )
    repair2_raw = await _request_plan_tool(repair_messages2)
    return _parse_and_validate_arguments(repair2_raw, context=context, min_tasks=min_tasks), {
        "initial": raw,
        "repair": repair1_raw,
        "repair2": repair2_raw,
        "repaired": True,
    }


def _resolve_exam_year(context: dict, exam_year: int | None) -> int:
    if exam_year is not None:
        return int(exam_year)
    profile = context.get("profile") if isinstance(context.get("profile"), dict) else {}
    if profile.get("exam_year"):
        return int(profile["exam_year"])
    return int(settings.default_exam_date.year)


async def generate_long_term_outline_preview(
    *,
    user_id: int,
    request_context: dict | None = None,
    valid_from: date | None = None,
    exam_year: int | None = None,
    diagnostic_test_id: str | None = None,
) -> LongTermOutlineOutcome:
    start_date = valid_from or now_utc().astimezone(SHANGHAI_TZ).date()
    prompt_meta, prompt_text = load_prompt("plan_long_term.md")
    loaded_context = request_context
    if loaded_context is None:
        loaded_context = await asyncio.to_thread(
            _load_plan_context_sync,
            user_id=user_id,
            diagnostic_test_id=diagnostic_test_id,
        )
    resolved_exam_year = _resolve_exam_year(loaded_context, exam_year)
    exam_date = get_exam_date(resolved_exam_year)
    phase_windows = _long_term_phase_windows(valid_from=start_date, exam_date=exam_date)
    request_json = {
        "prompt_version": prompt_meta.get("version") or settings.llm_plan_prompt_version,
        "model": llm_task_model(AGENT_GENERATOR_TASK),
        "tool_calling": True,
        "thinking": PLAN_THINKING_DISABLED,
        "valid_from": start_date.isoformat(),
        "valid_to": exam_date.isoformat(),
        "exam_year": resolved_exam_year,
        "exam_date": exam_date.isoformat(),
        "phase_windows": phase_windows,
        "context": loaded_context,
    }
    messages = [
        {"role": "system", "content": prompt_text},
        {
            "role": "user",
            "content": json.dumps(request_json, ensure_ascii=False),
        },
    ]

    if settings.agent_force_action_error == "llm_plan":
        return _fallback_long_term_outline_outcome(
            request_json=request_json,
            code="plan_validation_failed",
            message=PLAN_VALIDATION_MESSAGE,
        )

    try:
        raw = await _request_long_term_outline_tool(messages)
        parsed = _parse_and_validate_long_term_outline_arguments(raw, phase_windows=phase_windows)
    except DeepSeekError as exc:
        return _fallback_long_term_outline_outcome(request_json=request_json, code=exc.code, message=exc.message)
    except (ValidationError, PlanApplicationValidationError):
        return _fallback_long_term_outline_outcome(
            request_json=request_json,
            code="plan_validation_failed",
            message=PLAN_VALIDATION_MESSAGE,
        )

    return LongTermOutlineOutcome(
        status="succeeded",
        rationale=parsed.rationale,
        phases=parsed.phases,
        request_json=request_json,
        response_json=raw,
    )


async def generate_plan_preview(
    *,
    user_id: int,
    diagnostic_test_id: str | None,
    valid_from: date | None = None,
) -> PlanGenerationOutcome:
    start_date = valid_from or now_utc().astimezone(SHANGHAI_TZ).date()
    prompt_meta, prompt_text = load_prompt("plan_generate.md")
    loaded_context = await asyncio.to_thread(_load_plan_context_sync, user_id=user_id, diagnostic_test_id=diagnostic_test_id)
    week_window = natural_week_window(start_date, is_first_plan=bool(loaded_context.get("is_first_plan")))
    context = _with_plan_rules(
        loaded_context,
        requested_date=start_date,
        valid_from=week_window.valid_from,
        valid_to=week_window.valid_to,
    )
    context["plan_rules"]["dynamic_min_tasks"] = week_window.dynamic_min_tasks
    context["plan_rules"]["skipped_current_week"] = week_window.skipped_current_week
    request_json = {
        "prompt_version": prompt_meta.get("version") or settings.llm_plan_prompt_version,
        "model": llm_task_model(AGENT_GENERATOR_TASK),
        "tool_calling": True,
        "thinking": PLAN_THINKING_DISABLED,
        "valid_from": week_window.valid_from.isoformat(),
        "valid_to": week_window.valid_to.isoformat(),
        "dynamic_min_tasks": week_window.dynamic_min_tasks,
        "skipped_current_week": week_window.skipped_current_week,
        "context": context,
    }
    messages = _build_messages(prompt_text, context, week_window.valid_from, week_window.valid_to)

    if settings.agent_force_action_error == "llm_plan":
        return _fallback_outcome(
            request_json=request_json,
            code="plan_validation_failed",
            message=PLAN_VALIDATION_MESSAGE,
        )

    try:
        parsed, raw = await _parse_with_repair(
            messages,
            context=context,
            min_tasks=week_window.dynamic_min_tasks,
        )
    except DeepSeekError as exc:
        return _fallback_outcome(request_json=request_json, code=exc.code, message=exc.message)
    except (ValidationError, PlanApplicationValidationError):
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
