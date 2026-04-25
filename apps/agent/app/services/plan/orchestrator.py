from __future__ import annotations

import asyncio
from datetime import date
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
from app.core.config import settings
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
from app.models import LearningActivity, PlanGeneration, PlanTask, SelfAssessment, StudyPlan, Thread
from app.services import background_tasks
from app.services.plan.llm import PlanGenerationOutcome, generate_plan_preview
from app.services.thread_events import append_card_update_event, emit_assistant_message, find_owned_card, patch_message_card


_PLAN_GENERATOR = PlanGenerator()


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
) -> dict:
    generation = PlanGeneration(
        user_id=user_id,
        diagnostic_test_id=UUID(str(diagnostic_test_id)) if diagnostic_test_id else None,
        status="pending",
        model=settings.deepseek_generator_model,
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
        confidence_level=confidence_level,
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


def build_pending_plan_card(
    *,
    generation_id: str,
    diagnostic_test_id: str | None,
    scope: str = PLAN_CARD_DEFAULT_SCOPE,
    confidence_level: str = PLAN_CARD_DEFAULT_CONFIDENCE,
    is_first_plan: bool = False,
    previous_plan_id: str | None = None,
) -> dict:
    return _PLAN_GENERATOR.generate_pending_card(
        PendingPlanInput(
            generation_id=generation_id,
            diagnostic_test_id=diagnostic_test_id,
            scope=scope,
            confidence_level=confidence_level,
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
            rationale=generation_context.get("rationale") or "已生成 14 天学习计划。",
            tasks=[PlanTaskInput.from_record(task) for task in tasks],
            is_first_plan=is_first_plan,
            diagnostic_test_id=str(diagnostic_test_id) if diagnostic_test_id else None,
            previous_plan_id=str(previous_plan_id) if previous_plan_id else None,
        )
    )


def _active_actions(*, plan_available: bool = True) -> list[dict]:
    return _PLAN_GENERATOR.active_actions(plan_available=plan_available)


def _serialize_task(task: PlanTask) -> dict:
    return _PLAN_GENERATOR.serialize_task(PlanTaskInput.from_record(task))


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
                    is_active=False,
                    generation_context_json={
                        "generation_id": str(generation.id),
                        "rationale": outcome.rationale,
                        "request": outcome.request_json,
                        "diagnostic_test_id": str(generation.diagnostic_test_id) if generation.diagnostic_test_id else None,
                        "previous_plan_id": str(previous_plan_id) if previous_plan_id else None,
                    },
                )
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
        model=settings.deepseek_generator_model,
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
    tasks = db.scalars(select(PlanTask).where(PlanTask.plan_id == plan.id).order_by(PlanTask.sort_order.asc())).all()
    earliest_plan_id = db.scalar(
        select(StudyPlan.id).where(StudyPlan.user_id == user_id).order_by(StudyPlan.generated_at.asc()).limit(1)
    )
    return build_plan_card_from_plan(plan, tasks, is_first_plan=earliest_plan_id == plan.id)
