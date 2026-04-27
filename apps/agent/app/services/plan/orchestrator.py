from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from uuid import UUID

from fastapi import status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.cards.plan_card import (
    PLAN_CARD_DEFAULT_CONFIDENCE,
    PLAN_CARD_DEFAULT_MODE,
    PLAN_CARD_DEFAULT_SCOPE,
)
from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.core.config import AGENT_GENERATOR_TASK, llm_task_model, settings
from app.core.errors import api_error
from app.core.time import now_utc
from app.db.session import SessionLocal
from app.generators.plan import (
    PendingPlanInput,
    PlanCardInput,
    PlanGenerationResultPatchInput,
    PlanGenerator,
    PlanTaskInput,
)
from app.models import LearningActivity, PlanGeneration, PlanTask, SelfAssessment, StudyPlan, Thread, UserProfile
from app.services import background_tasks
from app.services.plan.dialog_hooks import maybe_emit_skipped_current_week_hook
from app.services.plan.llm import PlanGenerationOutcome, generate_plan_preview
from app.services.plan.llm import LongTermOutlineOutcome, generate_long_term_outline_preview
from app.services.thread_events import append_card_update_event, emit_assistant_message, find_owned_card, patch_message_card


_PLAN_GENERATOR = PlanGenerator()
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")
ROLLOVER_DECISIONS = {"today", "next_week", "skip", "manual"}
TASK_STATUS_VALUES = {"pending", "in_progress", "done", "skipped", "rolled_over"}


def compute_plan_confidence(
    db: Session,
    *,
    user_id: int,
    diagnostic_test_id: str | UUID | None,
) -> str:
    if diagnostic_test_id is not None:
        return "high"
    self_sections = set(
        db.scalars(
            select(SelfAssessment.section).where(
                and_(
                    SelfAssessment.user_id == user_id,
                    SelfAssessment.exam_code == SELF_ASSESSMENT_EXAM_CODE,
                )
            )
        ).all()
    )
    has_self_assessment = all(section in self_sections for section in SECTIONS)
    return "medium" if has_self_assessment else "low"


def is_first_plan_for_user(db: Session, *, user_id: int) -> bool:
    existing = db.scalar(select(StudyPlan.id).where(StudyPlan.user_id == user_id).limit(1))
    return existing is None


def create_pending_plan_card(
    db: Session,
    *,
    user_id: int,
    diagnostic_test_id: str | None = None,
    mode: str = PLAN_CARD_DEFAULT_MODE,
    scope: str | None = None,
    rationale: str | None = None,
) -> dict:
    generation = PlanGeneration(
        user_id=user_id,
        diagnostic_test_id=UUID(str(diagnostic_test_id)) if diagnostic_test_id else None,
        status="pending",
        mode=mode,
        model=llm_task_model(AGENT_GENERATOR_TASK),
        prompt_version=settings.llm_plan_prompt_version,
        started_at=now_utc(),
    )
    db.add(generation)
    db.flush()

    confidence_level = compute_plan_confidence(db, user_id=user_id, diagnostic_test_id=diagnostic_test_id)
    is_first_plan = is_first_plan_for_user(db, user_id=user_id)
    previous_plan_id = db.scalar(
        select(StudyPlan.id)
        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
        .limit(1)
    )

    return build_pending_plan_card(
        generation_id=str(generation.id),
        diagnostic_test_id=diagnostic_test_id,
        mode=mode,
        scope=scope or ("user" if mode == "long_term" else PLAN_CARD_DEFAULT_SCOPE),
        confidence_level=confidence_level,
        rationale=rationale or ("正在生成长期备考路径" if mode == "long_term" else "正在生成本周计划"),
        is_first_plan=is_first_plan,
        previous_plan_id=str(previous_plan_id) if previous_plan_id else None,
    )


def ensure_skip_to_plan_card(db: Session, *, user_id: int) -> tuple[dict, str, str]:
    already_active = db.scalar(
        select(StudyPlan.id).where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True))).limit(1)
    )
    if already_active is not None:
        raise api_error(status.HTTP_409_CONFLICT, "plan_already_active", "用户已有激活计划")

    in_flight = db.scalar(
        select(PlanGeneration.id)
        .where(and_(PlanGeneration.user_id == user_id, PlanGeneration.status == "pending"))
        .limit(1)
    )
    if in_flight is not None:
        raise api_error(status.HTTP_503_SERVICE_UNAVAILABLE, "llm_unavailable", "计划正在生成中")

    home_thread = db.scalar(
        select(Thread).where(and_(Thread.user_id == user_id, Thread.kind == "home")).with_for_update()
    )
    if home_thread is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "home_thread_not_found", "未找到主页会话，请先打开首页")

    plan_card = create_pending_plan_card(db, user_id=user_id, diagnostic_test_id=None)
    emit_assistant_message(db, thread=home_thread, content=[plan_card])
    return plan_card, plan_card["card_id"], plan_card["payload"]["generation_id"]


def ensure_skip_to_plan_cards(db: Session, *, user_id: int) -> list[tuple[dict, str, str]]:
    already_active = db.scalar(
        select(StudyPlan.id).where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True))).limit(1)
    )
    if already_active is not None:
        raise api_error(status.HTTP_409_CONFLICT, "plan_already_active", "用户已有激活计划")

    in_flight = db.scalar(
        select(PlanGeneration.id)
        .where(and_(PlanGeneration.user_id == user_id, PlanGeneration.status == "pending"))
        .limit(1)
    )
    if in_flight is not None:
        raise api_error(status.HTTP_503_SERVICE_UNAVAILABLE, "llm_unavailable", "计划正在生成中")

    home_thread = db.scalar(
        select(Thread).where(and_(Thread.user_id == user_id, Thread.kind == "home")).with_for_update()
    )
    if home_thread is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "home_thread_not_found", "未找到主页会话，请先打开首页")

    long_term_card = create_pending_plan_card(
        db,
        user_id=user_id,
        diagnostic_test_id=None,
        mode="long_term",
        scope="user",
        rationale="正在生成长期备考路径",
    )
    weekly_card = create_pending_plan_card(
        db,
        user_id=user_id,
        diagnostic_test_id=None,
        mode="weekly",
        scope=PLAN_CARD_DEFAULT_SCOPE,
        rationale="正在生成本周计划",
    )
    emit_assistant_message(db, thread=home_thread, content=[long_term_card, weekly_card])
    return [
        (long_term_card, long_term_card["card_id"], long_term_card["payload"]["generation_id"]),
        (weekly_card, weekly_card["card_id"], weekly_card["payload"]["generation_id"]),
    ]


def build_pending_plan_card(
    *,
    generation_id: str,
    diagnostic_test_id: str | None,
    mode: str = PLAN_CARD_DEFAULT_MODE,
    scope: str = PLAN_CARD_DEFAULT_SCOPE,
    confidence_level: str = PLAN_CARD_DEFAULT_CONFIDENCE,
    rationale: str = "正在生成本周计划",
    is_first_plan: bool = False,
    previous_plan_id: str | None = None,
) -> dict:
    return _PLAN_GENERATOR.generate_pending_card(
        PendingPlanInput(
            generation_id=generation_id,
            diagnostic_test_id=diagnostic_test_id,
            mode=mode,
            scope=scope,
            confidence_level=confidence_level,
            rationale=rationale,
            is_first_plan=is_first_plan,
            previous_plan_id=previous_plan_id,
        )
    )


def build_plan_card_from_plan(
    plan: StudyPlan,
    tasks: list[PlanTask],
    *,
    state: str | None = None,
    scope: str = PLAN_CARD_DEFAULT_SCOPE,
    confidence_level: str = PLAN_CARD_DEFAULT_CONFIDENCE,
    is_first_plan: bool = False,
    rollover: dict | None = None,
) -> dict:
    generation_context = plan.generation_context_json or {}
    diagnostic_test_id = generation_context.get("diagnostic_test_id")
    previous_plan_id = generation_context.get("previous_plan_id")
    return _PLAN_GENERATOR.generate_plan_card(
        PlanCardInput(
            plan_id=str(plan.id),
            valid_from=plan.valid_from,
            valid_to=plan.valid_to,
            is_active=bool(plan.is_active),
            state=state,
            scope=scope,
            confidence_level=confidence_level,
            rationale=generation_context.get("rationale") or "已生成本周学习计划。",
            tasks=[PlanTaskInput.from_record(task) for task in tasks],
            is_first_plan=is_first_plan,
            rollover=rollover,
            diagnostic_test_id=str(diagnostic_test_id) if diagnostic_test_id else None,
            previous_plan_id=str(previous_plan_id) if previous_plan_id else None,
        )
    )


def _active_actions(*, plan_available: bool = True) -> list[dict]:
    return _PLAN_GENERATOR.active_actions(plan_available=plan_available)


def _serialize_task(task: PlanTask) -> dict:
    return _PLAN_GENERATOR.serialize_task(PlanTaskInput.from_record(task))


def _today_shanghai() -> date:
    return datetime.now(SHANGHAI_TZ).date()


def _rollover_window(plan: StudyPlan, today: date) -> tuple[date, date, str] | None:
    if today > plan.valid_to:
        return plan.valid_from, plan.valid_to, "previous_week"
    if plan.valid_from < today <= plan.valid_to:
        yesterday = today - timedelta(days=1)
        return yesterday, yesterday, "yesterday"
    return None


def _next_monday(today: date) -> date:
    return today + timedelta(days=(7 - today.weekday()) % 7 or 7)


def _rollover_payload(*, tasks: list[PlanTask], window_start: date, window_end: date, source: str) -> dict | None:
    if not tasks:
        return None
    return {
        "variant": "with_rollover",
        "source": source,
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "task_ids": [str(task.id) for task in tasks],
        "task_count": len(tasks),
    }


def _coerce_uuid_list(values) -> list[UUID]:
    parsed: list[UUID] = []
    for value in values or []:
        try:
            parsed.append(UUID(str(value)))
        except (TypeError, ValueError):
            continue
    return parsed


def mark_rollovers_for_user(db: Session, *, user_id: int, plan: StudyPlan, today: date | None = None) -> dict | None:
    local_today = today or _today_shanghai()
    window = _rollover_window(plan, local_today)
    if window is None:
        return None
    window_start, window_end, source = window
    pending = db.scalars(
        select(PlanTask)
        .where(
            and_(
                PlanTask.user_id == user_id,
                PlanTask.plan_id == plan.id,
                PlanTask.date >= window_start,
                PlanTask.date <= window_end,
                PlanTask.status.in_(["pending", "in_progress"]),
                PlanTask.completed_at.is_(None),
                PlanTask.skipped_at.is_(None),
            )
        )
        .order_by(PlanTask.date.asc(), PlanTask.sort_order.asc(), PlanTask.id.asc())
        .with_for_update()
    ).all()
    for task in pending:
        task.status = "rolled_over"
    if pending:
        db.flush()

    candidates = db.scalars(
        select(PlanTask)
        .where(
            and_(
                PlanTask.user_id == user_id,
                PlanTask.plan_id == plan.id,
                PlanTask.date >= window_start,
                PlanTask.date <= window_end,
                PlanTask.status == "rolled_over",
                PlanTask.completed_at.is_(None),
                PlanTask.skipped_at.is_(None),
            )
        )
        .order_by(PlanTask.date.asc(), PlanTask.sort_order.asc(), PlanTask.id.asc())
    ).all()
    return _rollover_payload(tasks=candidates, window_start=window_start, window_end=window_end, source=source)


def _persist_plan_generation_sync(
    *,
    user_id: int,
    card_id: str,
    generation_id: str,
    outcome: PlanGenerationOutcome,
) -> None:
    with SessionLocal() as db:
        try:
            generation = db.scalar(
                select(PlanGeneration)
                .where(and_(PlanGeneration.id == UUID(generation_id), PlanGeneration.user_id == user_id))
                .with_for_update()
            )
            if generation is None:
                return

            now = now_utc()
            generation_meta = generation.response_json if isinstance(generation.response_json, dict) else {}
            autopilot_scheduled = bool(generation_meta.get("autopilot_scheduled"))
            rollover_source_task_ids = _coerce_uuid_list(generation_meta.get("rollover_task_ids"))
            profile = db.get(UserProfile, user_id)
            auto_activate = bool(autopilot_scheduled and profile and profile.plan_autopilot_adopted_at)
            generation.status = outcome.status
            generation.request_json = outcome.request_json
            generation.response_json = outcome.response_json
            generation.error_code = outcome.error_code
            generation.error_message = outcome.error_message
            generation.completed_at = now

            plan_id: str | None = None
            valid_from = date.fromisoformat(outcome.request_json["valid_from"])
            valid_to = date.fromisoformat(outcome.request_json["valid_to"])
            tasks_payload: list[dict] = []
            rollover_payload: dict | None = None
            if outcome.status == "succeeded":
                previous_plan_id = db.scalar(
                    select(StudyPlan.id)
                    .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
                    .limit(1)
                )
                plan = StudyPlan(
                    user_id=user_id,
                    valid_from=valid_from,
                    valid_to=valid_to,
                    is_active=auto_activate,
                    generation_context_json={
                        "generation_id": str(generation.id),
                        "rationale": outcome.rationale,
                        "request": outcome.request_json,
                        "diagnostic_test_id": str(generation.diagnostic_test_id) if generation.diagnostic_test_id else None,
                        "previous_plan_id": str(previous_plan_id) if previous_plan_id else None,
                        "is_autopilot": auto_activate,
                        "rollover_source_task_ids": [str(task_id) for task_id in rollover_source_task_ids],
                    },
                )
                if auto_activate:
                    old_active = db.scalars(
                        select(StudyPlan)
                        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
                        .with_for_update()
                    ).all()
                    for item in old_active:
                        item.is_active = False
                db.add(plan)
                db.flush()
                plan_id = str(plan.id)
                for sort_order, task in enumerate(outcome.tasks, start=1):
                    row = PlanTask(
                        plan_id=plan.id,
                        user_id=user_id,
                        date=task.date,
                        section=task.section,
                        task_type=task.task_type,
                        exam_code=task.exam_code,
                        mock_exam_year=task.mock_exam_year,
                        task_source="auto",
                        point_ids=list(task.point_ids or []),
                        estimated_minutes=task.estimated_minutes,
                        title=task.title,
                        narrative=task.narrative,
                        sort_order=sort_order,
                    )
                    db.add(row)
                    db.flush()
                    tasks_payload.append(_serialize_task(row))
                rollover_candidates: list[PlanTask] = []
                if rollover_source_task_ids:
                    source_tasks = db.scalars(
                        select(PlanTask)
                        .where(and_(PlanTask.user_id == user_id, PlanTask.id.in_(rollover_source_task_ids)))
                        .order_by(PlanTask.date.asc(), PlanTask.sort_order.asc(), PlanTask.id.asc())
                        .with_for_update()
                    ).all()
                    for source_task in source_tasks:
                        source_task.status = "rolled_over"
                        source_task.completed_at = None
                        source_task.skipped_at = None
                        clone = PlanTask(
                            plan_id=plan.id,
                            user_id=user_id,
                            date=valid_from,
                            section=source_task.section,
                            task_type=source_task.task_type,
                            exam_code=source_task.exam_code,
                            mock_exam_year=source_task.mock_exam_year,
                            task_source="rollover",
                            source=source_task.source,
                            ref_json=source_task.ref_json,
                            point_ids=list(source_task.point_ids or []),
                            estimated_minutes=int(source_task.estimated_minutes or 0),
                            title=source_task.title,
                            narrative=source_task.narrative,
                            sort_order=len(tasks_payload) + 1,
                            status="rolled_over",
                            rolled_from_task_id=source_task.id,
                            rolled_count=min(int(source_task.rolled_count or 0) + 1, 3),
                        )
                        db.add(clone)
                        db.flush()
                        rollover_candidates.append(clone)
                        tasks_payload.append(_serialize_task(clone))
                rollover_payload = _rollover_payload(
                    tasks=rollover_candidates,
                    window_start=valid_from,
                    window_end=valid_from,
                    source="weekly_autopilot",
                )
                if rollover_payload:
                    plan.generation_context_json = {
                        **(plan.generation_context_json or {}),
                        "rollover": rollover_payload,
                    }

            located = find_owned_card(db, user_id=user_id, card_id=UUID(card_id))
            original_payload = located.card.get("payload") or {}
            original_confidence = original_payload.get("confidence_level") or PLAN_CARD_DEFAULT_CONFIDENCE
            original_scope = original_payload.get("scope") or PLAN_CARD_DEFAULT_SCOPE
            original_mode = original_payload.get("mode") or PLAN_CARD_DEFAULT_MODE
            patch = _PLAN_GENERATOR.generate_result_patch(
                PlanGenerationResultPatchInput(
                    generation_id=str(generation.id),
                    plan_id=plan_id,
                    valid_from=valid_from,
                    valid_to=valid_to,
                    mode=original_mode,
                    scope=original_scope,
                    confidence_level=original_confidence,
                    rationale=outcome.rationale,
                    tasks=[PlanTaskInput.model_validate(task) for task in tasks_payload],
                    is_template=False,
                    rollover=rollover_payload if outcome.status == "succeeded" else None,
                    state="completed" if auto_activate and outcome.status == "succeeded" else "active",
                    error={
                        "code": outcome.error_code,
                        "message": outcome.error_message,
                    }
                    if outcome.status == "failed"
                    else None,
                )
            )
            patch_message_card(located.message, card_id=UUID(card_id), patch=patch)
            append_card_update_event(db, message=located.message, card_id=UUID(card_id), patch=patch)
            home_thread = None
            if outcome.status == "succeeded":
                home_thread = db.scalar(select(Thread).where(and_(Thread.user_id == user_id, Thread.kind == "home")).limit(1))
                if home_thread is not None:
                    maybe_emit_skipped_current_week_hook(
                        db,
                        user_id=user_id,
                        thread=home_thread,
                        generation_context=plan.generation_context_json or {},
                    )
            if generation_meta.get("async_retry") and outcome.status == "succeeded":
                if home_thread is None:
                    home_thread = db.scalar(select(Thread).where(and_(Thread.user_id == user_id, Thread.kind == "home")).limit(1))
                if home_thread is not None:
                    emit_assistant_message(db, thread=home_thread, content=[{"type": "text", "text": "你的计划已生成。"}])
            db.commit()
        except Exception:
            db.rollback()
            raise


def _persist_long_term_outline_generation_sync(
    *,
    user_id: int,
    card_id: str,
    generation_id: str,
    outcome: LongTermOutlineOutcome,
) -> None:
    with SessionLocal() as db:
        try:
            generation = db.scalar(
                select(PlanGeneration)
                .where(and_(PlanGeneration.id == UUID(generation_id), PlanGeneration.user_id == user_id))
                .with_for_update()
            )
            if generation is None:
                return

            generation.status = outcome.status
            generation.request_json = outcome.request_json
            generation.response_json = outcome.response_json
            generation.error_code = outcome.error_code
            generation.error_message = outcome.error_message
            generation.completed_at = now_utc()

            valid_from = date.fromisoformat(outcome.request_json["valid_from"])
            valid_to = date.fromisoformat(outcome.request_json["valid_to"])
            located = find_owned_card(db, user_id=user_id, card_id=UUID(card_id))
            original_payload = located.card.get("payload") or {}
            original_confidence = original_payload.get("confidence_level") or PLAN_CARD_DEFAULT_CONFIDENCE
            original_scope = original_payload.get("scope") or "user"
            patch = _PLAN_GENERATOR.generate_result_patch(
                PlanGenerationResultPatchInput(
                    generation_id=str(generation.id),
                    plan_id=None,
                    valid_from=valid_from,
                    valid_to=valid_to,
                    mode="long_term",
                    scope=original_scope,
                    confidence_level=original_confidence,
                    rationale=outcome.rationale,
                    phases=[phase.model_dump(mode="python") for phase in outcome.phases],
                    is_template=False,
                    state="active",
                    error={
                        "code": outcome.error_code,
                        "message": outcome.error_message,
                    }
                    if outcome.status == "failed"
                    else None,
                )
            )
            patch_message_card(located.message, card_id=UUID(card_id), patch=patch)
            append_card_update_event(db, message=located.message, card_id=UUID(card_id), patch=patch)
            db.commit()
        except Exception:
            db.rollback()
            raise


async def generate_plan_for_card(
    *,
    user_id: int,
    card_id: str,
    generation_id: str,
    diagnostic_test_id: str | None,
) -> None:
    outcome = await generate_plan_preview(user_id=user_id, diagnostic_test_id=diagnostic_test_id)
    await asyncio.to_thread(
        _persist_plan_generation_sync,
        user_id=user_id,
        card_id=card_id,
        generation_id=generation_id,
        outcome=outcome,
    )


async def generate_long_term_outline_for_card(
    *,
    user_id: int,
    card_id: str,
    generation_id: str,
    diagnostic_test_id: str | None,
) -> None:
    outcome = await generate_long_term_outline_preview(
        user_id=user_id,
        diagnostic_test_id=diagnostic_test_id,
    )
    await asyncio.to_thread(
        _persist_long_term_outline_generation_sync,
        user_id=user_id,
        card_id=card_id,
        generation_id=generation_id,
        outcome=outcome,
    )


def submit_plan_generation(
    *,
    user_id: int,
    card_id: str,
    generation_id: str,
    diagnostic_test_id: str | None,
) -> None:
    background_tasks.submit(
        lambda: generate_plan_for_card(
            user_id=user_id,
            card_id=card_id,
            generation_id=generation_id,
            diagnostic_test_id=diagnostic_test_id,
        )
    )


def submit_long_term_outline_generation(
    *,
    user_id: int,
    card_id: str,
    generation_id: str,
    diagnostic_test_id: str | None,
) -> None:
    background_tasks.submit(
        lambda: generate_long_term_outline_for_card(
            user_id=user_id,
            card_id=card_id,
            generation_id=generation_id,
            diagnostic_test_id=diagnostic_test_id,
        )
    )


def submit_plan_card_generations(
    *,
    user_id: int,
    cards: list[tuple[dict, str, str]],
    diagnostic_test_id: str | None,
) -> None:
    for card, card_id, generation_id in cards:
        payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
        mode = str(payload.get("mode") or PLAN_CARD_DEFAULT_MODE)
        if mode == "long_term":
            submit_long_term_outline_generation(
                user_id=user_id,
                card_id=card_id,
                generation_id=generation_id,
                diagnostic_test_id=diagnostic_test_id,
            )
        else:
            submit_plan_generation(
                user_id=user_id,
                card_id=card_id,
                generation_id=generation_id,
                diagnostic_test_id=diagnostic_test_id,
            )


def adopt_plan(db: Session, *, user_id: int, plan_id: str) -> dict:
    plan = db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.id == UUID(plan_id), StudyPlan.user_id == user_id))
        .with_for_update()
    )
    if plan is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "plan_not_found", "计划不存在或不属于当前用户")
    if plan.is_active:
        return {"plan_id": str(plan.id), "already_active": True}

    now = now_utc()
    old_active = db.scalars(
        select(StudyPlan).where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True))).with_for_update()
    ).all()
    for item in old_active:
        item.is_active = False

    plan.is_active = True
    profile = db.get(UserProfile, user_id)
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    if profile.plan_autopilot_adopted_at is None:
        profile.plan_autopilot_adopted_at = now
    activity = LearningActivity(
        user_id=user_id,
        type="plan_adoption",
        ref_type="study_plan",
        ref_id=str(plan.id),
        duration_ms=0,
        alignment="aligned",
        occurred_at=now,
    )
    db.add(activity)
    db.flush()
    return {"plan_id": str(plan.id), "learning_activity_id": str(activity.id), "adopted_at": now.isoformat()}


def patch_plan_card_task_completed(db: Session, *, user_id: int, plan_task_id) -> dict:
    task = db.scalar(
        select(PlanTask)
        .where(and_(PlanTask.id == UUID(str(plan_task_id)), PlanTask.user_id == user_id))
        .with_for_update()
    )
    if task is None:
        return {}
    tasks = db.scalars(select(PlanTask).where(PlanTask.plan_id == task.plan_id).order_by(PlanTask.sort_order.asc())).all()
    return {"payload": {"tasks": [_serialize_task(item) for item in tasks]}}


def set_plan_task_status(db: Session, *, user_id: int, plan_task_id, task_status: str) -> dict:
    normalized_status = str(task_status or "").strip()
    if normalized_status not in TASK_STATUS_VALUES:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "plan_task_status_invalid", "任务状态不合法")
    task = db.scalar(
        select(PlanTask)
        .where(and_(PlanTask.id == UUID(str(plan_task_id)), PlanTask.user_id == user_id))
        .with_for_update()
    )
    if task is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "plan_task_not_found", "计划任务不存在或不属于当前用户")

    now = now_utc()
    task.status = normalized_status
    if normalized_status == "done":
        task.completed_at = task.completed_at or now
        task.manual_completed_at = task.manual_completed_at or now
        task.skipped_at = None
    elif normalized_status == "skipped":
        task.skipped_at = task.skipped_at or now
        task.completed_at = None
        task.manual_completed_at = None
    elif normalized_status in {"pending", "in_progress", "rolled_over"}:
        task.completed_at = None
        task.skipped_at = None
        task.manual_completed_at = None

    db.flush()
    tasks = db.scalars(select(PlanTask).where(PlanTask.plan_id == task.plan_id).order_by(PlanTask.sort_order.asc())).all()
    return {"payload": {"tasks": [_serialize_task(item) for item in tasks]}}


def apply_rollover_decision(
    db: Session,
    *,
    user_id: int,
    task_ids: list[str],
    decision: str,
    today: date | None = None,
) -> dict:
    normalized_decision = str(decision or "").strip()
    if normalized_decision not in ROLLOVER_DECISIONS:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "rollover_decision_invalid", "补做决策不合法")
    parsed_ids = [UUID(str(item)) for item in task_ids if str(item or "").strip()]
    if not parsed_ids:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, "rollover_task_required", "缺少补做任务")

    local_today = today or _today_shanghai()
    next_week_date = _next_monday(local_today)
    now = now_utc()
    tasks = db.scalars(
        select(PlanTask)
        .where(
            and_(
                PlanTask.user_id == user_id,
                PlanTask.id.in_(parsed_ids),
                PlanTask.status == "rolled_over",
                PlanTask.completed_at.is_(None),
                PlanTask.skipped_at.is_(None),
            )
        )
        .order_by(PlanTask.date.asc(), PlanTask.sort_order.asc(), PlanTask.id.asc())
        .with_for_update()
    ).all()
    if not tasks:
        raise api_error(status.HTTP_404_NOT_FOUND, "rollover_task_not_found", "没有可处理的补做任务")

    if normalized_decision == "today":
        for task in tasks:
            task.date = local_today
            task.rolled_to_date = local_today
            task.rolled_count = min(int(task.rolled_count or 0) + 1, 3)
            task.task_source = "rollover"
            task.status = "pending"
    elif normalized_decision == "next_week":
        for task in tasks:
            task.date = next_week_date
            task.rolled_to_date = next_week_date
            task.rolled_count = min(int(task.rolled_count or 0) + 1, 3)
            task.task_source = "rollover"
            task.status = "pending"
    elif normalized_decision == "skip":
        for task in tasks:
            task.status = "skipped"
            task.skipped_at = now

    db.flush()
    plan_id = tasks[0].plan_id
    all_tasks = db.scalars(select(PlanTask).where(PlanTask.plan_id == plan_id).order_by(PlanTask.sort_order.asc())).all()
    remaining = [task for task in all_tasks if task.status == "rolled_over" and task.completed_at is None and task.skipped_at is None]
    rollover = None
    if remaining:
        dates = [task.date for task in remaining]
        rollover = _rollover_payload(
            tasks=remaining,
            window_start=min(dates),
            window_end=max(dates),
            source="manual",
        )
    return {"payload": {"tasks": [_serialize_task(item) for item in all_tasks], "rollover": rollover}}


def regenerate_plan(db: Session, *, user_id: int, diagnostic_test_id: str) -> PlanGeneration:
    recent = db.scalar(
        select(PlanGeneration)
        .where(and_(PlanGeneration.user_id == user_id, PlanGeneration.status == "pending"))
        .order_by(PlanGeneration.created_at.desc())
    )
    if recent is not None:
        raise api_error(status.HTTP_503_SERVICE_UNAVAILABLE, "llm_unavailable", "计划正在生成中")

    generation = PlanGeneration(
        user_id=user_id,
        diagnostic_test_id=UUID(str(diagnostic_test_id)),
        status="pending",
        mode="weekly",
        model=llm_task_model(AGENT_GENERATOR_TASK),
        prompt_version=settings.llm_plan_prompt_version,
        started_at=now_utc(),
    )
    db.add(generation)
    db.flush()
    return generation


def load_latest_plan_card(db: Session, *, user_id: int) -> dict | None:
    plan = db.scalar(
        select(StudyPlan).where(StudyPlan.user_id == user_id).order_by(StudyPlan.generated_at.desc())
    )
    if plan is None:
        return None
    rollover = mark_rollovers_for_user(db, user_id=user_id, plan=plan)
    tasks = db.scalars(select(PlanTask).where(PlanTask.plan_id == plan.id).order_by(PlanTask.sort_order.asc())).all()
    earliest_plan_id = db.scalar(
        select(StudyPlan.id).where(StudyPlan.user_id == user_id).order_by(StudyPlan.generated_at.asc()).limit(1)
    )
    return build_plan_card_from_plan(plan, tasks, is_first_plan=earliest_plan_id == plan.id, rollover=rollover)
