from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import now_utc
from app.models import Message, PlanTask, StudyPlan, Thread, UserProfile
from app.prompts import load_prompt
from app.services import deepseek
from app.services.plan.arc import current_exam_arc, get_exam_date
from app.services.plan.phases import phase_for_days_until_exam
from app.services.thread_events import emit_assistant_message


logger = logging.getLogger(__name__)
SHANGHAI = ZoneInfo("Asia/Shanghai")
HOOK_TOOL_NAME = "speak_plan_dialog_hook"
HOOK_TOOL_CHOICE = {"type": "function", "function": {"name": HOOK_TOOL_NAME}}
HOOK_NAMED_TOOL_CHOICE_UNSUPPORTED_MODELS = {"deepseek-chat", "deepseek-reasoner"}

PlanDialogScenario = Literal[
    "exam_year_changed",
    "low_practice_score",
    "close_autopilot_clarification",
    "skipped_current_week_transition",
    "phase_duration_question",
    "primary_subject_switch_question",
    "cross_week_phase_transition_notice",
]

_HOOK_TOOL = {
    "type": "function",
    "function": {
        "name": HOOK_TOOL_NAME,
        "description": "生成 408 计划相关主动对话引导。",
        "parameters": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "should_speak": {"type": "boolean"},
                "message": {"type": "string", "maxLength": 400},
            },
            "required": ["should_speak", "message"],
        },
    },
}


class PlanDialogHookResult(BaseModel):
    should_speak: bool = False
    message: str = Field(default="", max_length=400)


def _today_shanghai() -> date:
    return now_utc().astimezone(SHANGHAI).date()


def _latest_plan(db: Session, *, user_id: int) -> StudyPlan | None:
    return db.scalar(select(StudyPlan).where(StudyPlan.user_id == user_id).order_by(StudyPlan.generated_at.desc()))


def _active_plan(db: Session, *, user_id: int) -> StudyPlan | None:
    return db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
        .order_by(StudyPlan.generated_at.desc())
    )


def _plan_phase(plan: StudyPlan | None) -> str | None:
    context = plan.generation_context_json if plan is not None and isinstance(plan.generation_context_json, dict) else {}
    request = context.get("request") if isinstance(context.get("request"), dict) else {}
    request_context = request.get("context") if isinstance(request.get("context"), dict) else {}
    rules = request_context.get("plan_rules") if isinstance(request_context.get("plan_rules"), dict) else {}
    phase = rules.get("phase")
    return str(phase) if phase in {"foundation", "intensive", "sprint"} else None


def _plan_rules(plan: StudyPlan | None) -> dict:
    context = plan.generation_context_json if plan is not None and isinstance(plan.generation_context_json, dict) else {}
    request = context.get("request") if isinstance(context.get("request"), dict) else {}
    request_context = request.get("context") if isinstance(request.get("context"), dict) else {}
    rules = request_context.get("plan_rules") if isinstance(request_context.get("plan_rules"), dict) else {}
    return dict(rules)


def _profile_context(profile: UserProfile | None) -> dict:
    if profile is None:
        return {}
    return {
        "daily_minutes_weekday": profile.daily_minutes_weekday,
        "daily_minutes_weekend": profile.daily_minutes_weekend,
        "learning_mode": profile.learning_mode,
        "primary_subject": profile.primary_subject,
        "exam_year": profile.exam_year,
        "autopilot_enabled": profile.plan_autopilot_adopted_at is not None,
    }


def _task_summary(db: Session, *, user_id: int, plan: StudyPlan | None) -> dict:
    if plan is None:
        return {}
    rows = db.execute(
        select(PlanTask.task_type, PlanTask.status, func.count())
        .where(and_(PlanTask.user_id == user_id, PlanTask.plan_id == plan.id))
        .group_by(PlanTask.task_type, PlanTask.status)
    ).all()
    by_type: dict[str, dict[str, int]] = {}
    for task_type, status, count in rows:
        slot = by_type.setdefault(str(task_type), {})
        slot[str(status)] = int(count or 0)
    return by_type


def _base_context(db: Session, *, user_id: int) -> dict:
    profile = db.get(UserProfile, user_id)
    plan = _latest_plan(db, user_id=user_id)
    today = _today_shanghai()
    plan_payload: dict[str, Any] = {}
    if plan is not None:
        plan_payload = {
            "id": str(plan.id),
            "valid_from": plan.valid_from.isoformat(),
            "valid_to": plan.valid_to.isoformat(),
            "is_active": bool(plan.is_active),
            "phase": _plan_phase(plan),
            "rules": _plan_rules(plan),
            "task_summary": _task_summary(db, user_id=user_id, plan=plan),
        }
    arc_payload: dict[str, Any] = {}
    if profile is not None and profile.exam_year is not None:
        arc = current_exam_arc(today=today, exam_year=int(profile.exam_year), is_first_plan=False)
        arc_payload = {
            "exam_year": arc.exam_year,
            "exam_date": arc.exam_date.isoformat(),
            "days_until_exam": arc.days_until_exam,
            "phase": arc.phase,
            "default_learning_mode": arc.default_learning_mode,
        }
    return {
        "today": today.isoformat(),
        "timezone": "Asia/Shanghai",
        "profile": _profile_context(profile),
        "arc": arc_payload,
        "latest_plan": plan_payload,
    }


def _hook_key(*, scenario: str, trigger: str, signature: str | None) -> str:
    return f"{scenario}:{trigger}:{signature or 'default'}"


def _has_emitted_hook(db: Session, *, user_id: int, key: str) -> bool:
    messages = db.scalars(
        select(Message)
        .where(and_(Message.user_id == user_id, Message.role == "assistant"))
        .order_by(Message.created_at.desc())
        .limit(100)
    ).all()
    for message in messages:
        meta = message.meta if isinstance(message.meta, dict) else {}
        hook = meta.get("plan_dialog_hook") if isinstance(meta.get("plan_dialog_hook"), dict) else {}
        if hook.get("key") == key:
            return True
    return False


def has_recent_plan_dialog_hook(
    db: Session,
    *,
    thread: Thread,
    scenario: PlanDialogScenario,
    limit: int = 12,
) -> bool:
    messages = db.scalars(
        select(Message)
        .where(and_(Message.thread_id == thread.id, Message.role == "assistant"))
        .order_by(Message.created_at.desc())
        .limit(limit)
    ).all()
    for message in messages:
        meta = message.meta if isinstance(message.meta, dict) else {}
        hook = meta.get("plan_dialog_hook") if isinstance(meta.get("plan_dialog_hook"), dict) else {}
        if hook.get("scenario") == scenario:
            return True
    return False


def _build_messages(*, prompt_body: str, payload: dict) -> list[dict]:
    return [
        {"role": "system", "content": prompt_body},
        {
            "role": "user",
            "content": json.dumps(payload, ensure_ascii=False, sort_keys=True),
        },
    ]


def _hook_tool_choice_for_model(model: str) -> str | dict | None:
    if model in HOOK_NAMED_TOOL_CHOICE_UNSUPPORTED_MODELS:
        return None
    return HOOK_TOOL_CHOICE


async def _request_hook_message_async(payload: dict) -> str | None:
    prompt_meta, prompt_body = load_prompt("plan_dialog_hooks.md")
    model = settings.deepseek_generator_model
    tool_call = await deepseek.request_tool_completion(
        messages=_build_messages(prompt_body=prompt_body, payload={**payload, "prompt_version": prompt_meta.get("version")}),
        tools=[_HOOK_TOOL],
        timeout_seconds=min(int(settings.llm_plan_timeout_seconds or 90), 45),
        temperature=0.2,
        max_retries=0,
        model=model,
        tool_choice=_hook_tool_choice_for_model(model),
        thinking={"type": "enabled"},
    )
    if tool_call.name != HOOK_TOOL_NAME:
        return None
    parsed = PlanDialogHookResult.model_validate(tool_call.arguments)
    if not parsed.should_speak:
        return None
    message = parsed.message.strip()
    return message or None


def _generate_hook_message(payload: dict) -> str | None:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        try:
            return asyncio.run(_request_hook_message_async(payload))
        except (deepseek.DeepSeekError, ValidationError, RuntimeError, ValueError) as exc:
            logger.warning("plan dialog hook generation failed: %s", exc)
            return None
    logger.warning("plan dialog hook generation skipped inside running event loop")
    return None


def build_plan_dialog_hook_content(
    db: Session,
    *,
    user_id: int,
    scenario: PlanDialogScenario,
    trigger: str,
    context: dict | None = None,
) -> list[dict] | None:
    payload = {
        "scenario": scenario,
        "trigger": trigger,
        "context": {
            **_base_context(db, user_id=user_id),
            **(context or {}),
        },
    }
    message = _generate_hook_message(payload)
    if message is None:
        return None
    return [{"type": "text", "text": message}]


def emit_plan_dialog_hook(
    db: Session,
    *,
    user_id: int,
    thread: Thread,
    scenario: PlanDialogScenario,
    trigger: str,
    context: dict | None = None,
    signature: str | None = None,
) -> bool:
    key = _hook_key(scenario=scenario, trigger=trigger, signature=signature)
    if _has_emitted_hook(db, user_id=user_id, key=key):
        return False
    content = build_plan_dialog_hook_content(
        db,
        user_id=user_id,
        scenario=scenario,
        trigger=trigger,
        context=context,
    )
    if content is None:
        return False
    emit_assistant_message(
        db,
        thread=thread,
        content=content,
        meta={"plan_dialog_hook": {"scenario": scenario, "trigger": trigger, "key": key}},
    )
    return True


def emit_exam_year_changed_hook(
    db: Session,
    *,
    user_id: int,
    thread: Thread,
    old_exam_year: int | None,
    new_exam_year: int,
) -> bool:
    old_phase = None
    new_phase = None
    today = _today_shanghai()
    if old_exam_year is not None:
        old_phase = phase_for_days_until_exam((get_exam_date(int(old_exam_year)) - today).days)
    new_phase = phase_for_days_until_exam((get_exam_date(int(new_exam_year)) - today).days)
    return emit_plan_dialog_hook(
        db,
        user_id=user_id,
        thread=thread,
        scenario="exam_year_changed",
        trigger="profile_exam_year_updated",
        signature=f"{old_exam_year}->{new_exam_year}",
        context={
            "exam_year_change": {
                "old_exam_year": old_exam_year,
                "new_exam_year": new_exam_year,
                "old_phase": old_phase,
                "new_phase": new_phase,
            }
        },
    )


def _phase_crossed_yesterday(*, today: date, exam_year: int) -> dict | None:
    yesterday = today - timedelta(days=1)
    previous_days = (get_exam_date(exam_year) - yesterday).days
    current_days = (get_exam_date(exam_year) - today).days
    previous_phase = phase_for_days_until_exam(previous_days)
    current_phase = phase_for_days_until_exam(current_days)
    if previous_phase == current_phase:
        return None
    return {
        "previous_days_until_exam": previous_days,
        "current_days_until_exam": current_days,
        "previous_phase": previous_phase,
        "current_phase": current_phase,
    }


def _primary_subject_milestone(db: Session, *, user_id: int, profile: UserProfile) -> dict | None:
    primary_subject = profile.primary_subject
    if not primary_subject:
        return None
    tasks = db.scalars(
        select(PlanTask)
        .where(
            and_(
                PlanTask.user_id == user_id,
                PlanTask.section == primary_subject,
                PlanTask.task_type == "lecture",
            )
        )
        .order_by(PlanTask.date.asc(), PlanTask.sort_order.asc())
    ).all()
    if not tasks:
        return None
    done_count = sum(1 for task in tasks if task.status == "done")
    done_rate = done_count / len(tasks)
    first_date = min(task.date for task in tasks)
    days_since_start = (_today_shanghai() - first_date).days
    if len(tasks) >= 3 and done_rate > 0.8:
        return {
            "primary_subject": primary_subject,
            "milestone": "done_rate_over_80",
            "done_count": done_count,
            "total_count": len(tasks),
            "done_rate": round(done_rate, 3),
        }
    if days_since_start >= 28:
        return {
            "primary_subject": primary_subject,
            "milestone": "active_for_4_weeks",
            "done_count": done_count,
            "total_count": len(tasks),
            "days_since_start": days_since_start,
        }
    return None


def maybe_emit_plan_open_hooks(
    db: Session,
    *,
    user_id: int,
    thread: Thread,
    today: date | None = None,
) -> int:
    if thread.kind != "home":
        return 0
    profile = db.get(UserProfile, user_id)
    if profile is None:
        return 0
    today = today or _today_shanghai()
    emitted = 0
    phase_crossing = _phase_crossed_yesterday(today=today, exam_year=int(profile.exam_year)) if profile.exam_year else None
    if phase_crossing is not None:
        signature = f"{today.isoformat()}:{phase_crossing['previous_phase']}->{phase_crossing['current_phase']}"
        emitted += int(
            emit_plan_dialog_hook(
                db,
                user_id=user_id,
                thread=thread,
                scenario="phase_duration_question",
                trigger="first_open_after_phase_boundary",
                signature=signature,
                context={"phase_crossing": phase_crossing},
            )
        )
    active_plan = _active_plan(db, user_id=user_id)
    plan_phase = _plan_phase(active_plan)
    if profile.exam_year and active_plan is not None and plan_phase is not None:
        current_arc = current_exam_arc(today=today, exam_year=int(profile.exam_year), is_first_plan=False)
        if current_arc.phase != plan_phase and active_plan.valid_from <= today <= active_plan.valid_to:
            signature = f"{active_plan.id}:{plan_phase}->{current_arc.phase}"
            emitted += int(
                emit_plan_dialog_hook(
                    db,
                    user_id=user_id,
                    thread=thread,
                    scenario="cross_week_phase_transition_notice",
                    trigger="first_open_after_midweek_phase_change",
                    signature=signature,
                    context={
                        "phase_crossing": {
                            "plan_phase": plan_phase,
                            "current_phase": current_arc.phase,
                            "days_until_exam": current_arc.days_until_exam,
                            "plan_valid_from": active_plan.valid_from.isoformat(),
                            "plan_valid_to": active_plan.valid_to.isoformat(),
                        }
                    },
                )
            )
    milestone = _primary_subject_milestone(db, user_id=user_id, profile=profile)
    if milestone is not None:
        emitted += int(
            emit_plan_dialog_hook(
                db,
                user_id=user_id,
                thread=thread,
                scenario="primary_subject_switch_question",
                trigger="first_open_primary_subject_milestone",
                signature=f"{milestone['primary_subject']}:{milestone['milestone']}",
                context={"primary_subject_milestone": milestone},
            )
        )
    return emitted


def maybe_emit_skipped_current_week_hook(
    db: Session,
    *,
    user_id: int,
    thread: Thread,
    generation_context: dict,
) -> bool:
    request = generation_context.get("request") if isinstance(generation_context.get("request"), dict) else {}
    skipped = bool(request.get("skipped_current_week"))
    if not skipped:
        return False
    valid_from = str(request.get("valid_from") or "")
    return emit_plan_dialog_hook(
        db,
        user_id=user_id,
        thread=thread,
        scenario="skipped_current_week_transition",
        trigger="plan_generation_skipped_current_week",
        signature=valid_from or datetime.now(tz=SHANGHAI).date().isoformat(),
        context={"skipped_current_week": request},
    )
