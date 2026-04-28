"""Picture Model onboarding runner.

流程：
  load_state
    -> Master LLM: 自然回复 + signals
    -> Harvest LLM: candidate_slots
    -> Guard: 提交/待确认/丢弃
    -> persist
    -> emit reply
"""

from __future__ import annotations

import logging
from typing import Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, select

from app.cards.self_assessment import SECTIONS
from app.db.session import SessionLocal
from app.models import Message, Thread, UserProfile
from app.services.diagnostic_service import build_diagnostic_card
from app.services.handlers.self_assessment import apply_partial_self_assessment
from app.services.onboarding.guard import (
    GuardResult,
    apply_guard,
)
from app.services.onboarding.harvest import (
    CandidateSlot,
    call_harvest_llm,
    deterministic_profile_slots,
    deterministic_section_slots,
)
from app.services.onboarding.master import call_master_llm, fallback_reply_for_state
from app.services.onboarding.policy import CoachingDecision, decide_next_action
from app.services.onboarding.state import (
    PLAN_REQUIRED_FACT_SOURCES,
    OnboardingState,
    derive_stage_hint,
    is_ready_for_initial_plan,
    load_state,
    persist_meta,
)
from app.services.onboarding.time_context import build_time_context, today_shanghai
from app.services.plan import ensure_skip_to_plan_cards, submit_plan_card_generations
from app.services.plan.dialog_hooks import emit_exam_year_changed_hook
from app.services.thread_events import emit_assistant_message

logger = logging.getLogger(__name__)


def _message_text(message: Message | None) -> str:
    if message is None or not isinstance(message.content, list):
        return ""
    parts: list[str] = []
    for part in message.content:
        if isinstance(part, dict) and part.get("type") == "text":
            text = part.get("text")
            if isinstance(text, str):
                parts.append(text)
    return "".join(parts).strip()


def _conversation_tail(db, *, thread_id, limit: int = 10) -> list[dict[str, str]]:
    rows = db.scalars(
        select(Message)
        .where(Message.thread_id == UUID(str(thread_id)))
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit)
    ).all()
    turns: list[dict[str, str]] = []
    for row in reversed(rows):
        text = _message_text(row)
        if text:
            turns.append({"role": row.role, "content": text})
    return turns


def _recent_user_utterances(turns: list[dict[str, str]], *, limit: int = 2) -> list[str]:
    return [turn["content"] for turn in turns if turn.get("role") == "user"][-limit:]


def _ensure_user_profile(db, *, user_id: int) -> UserProfile:
    profile = db.get(UserProfile, user_id)
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    return profile


def _upsert_user_profile_from_guard(
    db,
    *,
    user_id: int,
    result: GuardResult,
) -> Optional[dict]:
    if not result.committed_profile:
        _ensure_user_profile(db, user_id=user_id)
        return None

    profile = _ensure_user_profile(db, user_id=user_id)
    old_exam_year = profile.exam_year
    for key, value in result.committed_profile.items():
        if value is not None:
            setattr(profile, key, value)

    new_exam_year = profile.exam_year
    if (
        old_exam_year is not None
        and new_exam_year is not None
        and int(old_exam_year) != int(new_exam_year)
    ):
        return {"old_exam_year": int(old_exam_year), "new_exam_year": int(new_exam_year)}
    return None


def _persist_sections(db, *, user_id: int, result: GuardResult) -> None:
    if not result.committed_sections:
        return
    deltas = [
        {"section": section, "level": level, "notes": None}
        for section, level in result.committed_sections.items()
    ]
    apply_partial_self_assessment(db, user_id=user_id, deltas=deltas)


async def run_onboarding_turn(*, thread_id, user_id: int, user_message_id) -> None:
    try:
        return await _run_onboarding_turn_impl(
            thread_id=thread_id, user_id=user_id, user_message_id=user_message_id
        )
    except Exception:
        logger.exception("[picture] run_onboarding_turn failed")
        raise


async def _run_onboarding_turn_impl(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        state = load_state(db, user_id=user_id)
        user_message = db.get(Message, UUID(str(user_message_id)))
        user_text = _message_text(user_message)
        recent_turns = _conversation_tail(db, thread_id=thread_id, limit=10)

    if not user_text:
        return

    today = today_shanghai()
    time_context = build_time_context(today)
    dialogue_meta = dict(state.dialogue_meta)
    pre_decision = decide_next_action(
        state,
        dialogue_meta=dialogue_meta,
        user_intent="casual",
        latest_user_text=user_text,
    )

    master = await call_master_llm(
        state,
        recent_turns=recent_turns,
        time_context=time_context,
        decision=pre_decision,
        dialogue_meta=dialogue_meta,
    )
    recent_user_utterances = _recent_user_utterances(recent_turns, limit=2)
    candidate_slots = await call_harvest_llm(
        state,
        user_utterances=recent_user_utterances,
        signals=master.signals,
        time_context=time_context,
    )
    candidate_slots = _merge_candidate_slots(
        candidate_slots,
        deterministic_section_slots(user_text) + deterministic_profile_slots(user_text),
    )
    guard_result = apply_guard(
        state,
        candidate_slots,
        latest_user_text=user_text,
        recent_user_utterances=recent_user_utterances,
        today=today,
    )
    next_state = _state_after_guard(state, guard_result)
    last_round_progress = _last_round_progress_by_topic(guard_result)
    decision = decide_next_action(
        next_state,
        dialogue_meta=dialogue_meta,
        last_round_progress=last_round_progress,
        user_intent=master.user_intent,
        latest_user_text=user_text,
    )
    logger.warning(
        "[onboarding] policy decision=%s focus=%s avoid=%s intent=%s ready_plan=%s pending=%s last_topic=%s streak=%s",
        decision.next_action,
        decision.focus_topic,
        decision.avoid_topics,
        master.user_intent,
        is_ready_for_initial_plan(next_state),
        list(next_state.pending_proposals.keys()),
        dialogue_meta.get("last_assistant_topic"),
        dialogue_meta.get("no_progress_streak"),
    )
    if decision.next_action == "generate_assumption_plan":
        _inject_assumption_defaults(guard_result, state=next_state, today=today)
        next_state = _state_after_guard(state, guard_result)
    profile_beliefs = {**state.beliefs, **guard_result.belief_updates}
    next_dialogue_meta = _updated_dialogue_meta(
        current=dialogue_meta,
        previous_state=state,
        guard_result=guard_result,
        decision=decision,
        last_question_topic=master.last_question_topic,
    )

    post_commit = None
    exam_year_change = None
    with SessionLocal() as db:
        try:
            thread = _load_thread_locked(db, thread_id=thread_id, user_id=user_id)
            if thread is None:
                db.rollback()
                return

            _persist_sections(db, user_id=user_id, result=guard_result)
            exam_year_change = _upsert_user_profile_from_guard(
                db, user_id=user_id, result=guard_result
            )
            persist_meta(
                db,
                user_id=user_id,
                pending_proposals=guard_result.pending_proposals,
                profile_beliefs=profile_beliefs,
                dialogue_meta=next_dialogue_meta,
            )

            reply_text = _reply_for_decision(master_reply=master.reply, master_fallback_used=master.fallback_used, decision=decision)
            emit_assistant_message(
                db, thread=thread, content=[{"type": "text", "text": reply_text}]
            )

            if exam_year_change is not None:
                emit_exam_year_changed_hook(
                    db,
                    user_id=user_id,
                    thread=thread,
                    old_exam_year=exam_year_change["old_exam_year"],
                    new_exam_year=exam_year_change["new_exam_year"],
                )

            if decision.next_action in {"generate_initial_plan", "generate_assumption_plan"}:
                try:
                    plan_cards = ensure_skip_to_plan_cards(db, user_id=user_id)

                    def submit_pending_plan_generation() -> None:
                        submit_plan_card_generations(
                            user_id=user_id,
                            cards=plan_cards,
                            diagnostic_test_id=None,
                        )

                    post_commit = submit_pending_plan_generation
                except HTTPException as exc:
                    emit_assistant_message(
                        db,
                        thread=thread,
                        content=[{"type": "text", "text": _skip_error_reply(exc)}],
                    )
            elif decision.next_action == "suggest_diagnostic":
                emit_assistant_message(
                    db, thread=thread, content=[build_diagnostic_card(db, user_id=user_id)]
                )

            db.commit()
        except Exception:
            db.rollback()
            raise

    if post_commit is not None:
        post_commit()


def _merge_candidate_slots(
    llm_slots: list[CandidateSlot],
    deterministic_slots: list[CandidateSlot],
) -> list[CandidateSlot]:
    if not deterministic_slots:
        return llm_slots
    deterministic_fields = {slot.field for slot in deterministic_slots}
    return [slot for slot in llm_slots if slot.field not in deterministic_fields] + deterministic_slots


def _state_after_guard(state: OnboardingState, result: GuardResult) -> OnboardingState:
    sections = dict(state.sections)
    sections.update(result.committed_sections)
    profile = state.profile_values()
    profile.update(result.committed_profile)
    next_state = OnboardingState(
        sections=sections,
        daily_minutes_weekday=profile.get("daily_minutes_weekday"),
        daily_minutes_weekend=profile.get("daily_minutes_weekend"),
        learning_mode=profile.get("learning_mode"),
        primary_subject=profile.get("primary_subject"),
        exam_year=profile.get("exam_year"),
        pending_proposals=dict(result.pending_proposals),
        beliefs={**state.beliefs, **result.belief_updates},
        dialogue_meta=dict(state.dialogue_meta),
    )
    next_state.current_stage = derive_stage_hint(next_state)
    return next_state


def _reply_for_decision(
    *,
    master_reply: str,
    master_fallback_used: bool,
    decision: CoachingDecision,
) -> str:
    if decision.next_action in {"generate_initial_plan", "generate_assumption_plan", "suggest_diagnostic"}:
        return fallback_reply_for_state(decision)
    if master_fallback_used:
        return fallback_reply_for_state(decision)
    return master_reply


def _inject_assumption_defaults(
    guard_result: GuardResult,
    *,
    state: OnboardingState,
    today,
) -> None:
    """聚合用户长时间不给信息时的兜底假设。

    把缺失的 sections / profile 字段以 user_implied_confirmed 的身份写入 belief，
    标记 confidence=low + evidence_span="<assumption_default>"，下游 plan 生成
    可借此识别这是兜底数据并提示用户调整。"""
    from app.services.onboarding.state import ProfileBelief
    from app.services.onboarding.time_context import valid_exam_years

    span = "<assumption_default>"
    for section_name in SECTIONS:
        field_name = f"sections.{section_name}"
        if state.beliefs.get(field_name) is None or not state.beliefs[field_name].usable_for_plan:
            guard_result.committed_sections[section_name] = "basic"
            guard_result.belief_updates[field_name] = ProfileBelief(
                value="basic",
                confidence="low",
                source="user_implied_confirmed",
                evidence_span=span,
                updated_turn_id=None,
                usable_for_plan=True,
            )

    profile_defaults = {
        "exam_year": (valid_exam_years(today) or [today.year + 1])[0],
        # 兜底默认值放宽到接近常规备考用户区间，避免 weekly plan validator
        # 在 daily_limit 上反复 reject。
        "daily_minutes_weekday": 180,
        "daily_minutes_weekend": 300,
        "learning_mode": "sequential",
        "primary_subject": "DS",
    }
    for field_name, default_value in profile_defaults.items():
        existing = state.beliefs.get(field_name)
        if existing is not None and existing.usable_for_plan:
            continue
        guard_result.committed_profile[field_name] = default_value
        guard_result.belief_updates[field_name] = ProfileBelief(
            value=default_value,
            confidence="low",
            source="user_implied_confirmed",
            evidence_span=span,
            updated_turn_id=None,
            usable_for_plan=True,
        )


def _updated_dialogue_meta(
    *,
    current: dict,
    previous_state: OnboardingState,
    guard_result: GuardResult,
    decision: CoachingDecision,
    last_question_topic: str | None,
) -> dict:
    if _guard_made_progress(previous_state, guard_result):
        no_progress_streak = 0
    else:
        no_progress_streak = int(current.get("no_progress_streak") or 0) + 1

    return {
        "no_progress_streak": no_progress_streak,
        "last_assistant_topic": last_question_topic,
    }


def _last_round_progress_by_topic(guard_result: GuardResult) -> dict[str, bool]:
    progress: dict[str, bool] = {}
    for field_name, belief in guard_result.belief_updates.items():
        if belief.source == "system_default":
            continue
        topic = _topic_for_field_name(field_name)
        if topic is not None:
            progress[topic] = True
    return progress


def _topic_for_field_name(field_name: str) -> str | None:
    if field_name.startswith("sections."):
        return "sections"
    if field_name in {"daily_minutes_weekday", "daily_minutes_weekend"}:
        return "time"
    if field_name == "learning_mode":
        return "mode"
    if field_name == "primary_subject":
        return "primary"
    if field_name == "exam_year":
        return "year"
    return None


def _guard_made_progress(previous_state: OnboardingState, guard_result: GuardResult) -> bool:
    """只在有"新增或值变化"且 source 在白名单内的 belief 时算进展。

    这道判定避免 LLM 反复在同一字段 re-commit 同样的值（例如用户连续说
    "四科零基础"），把 streak 永远压在 0；assumption plan 触发条件依赖
    streak >= 2 才能在用户拒绝合作时及时降级。"""
    for field_name, belief in guard_result.belief_updates.items():
        if belief.source not in PLAN_REQUIRED_FACT_SOURCES:
            continue
        previous = previous_state.beliefs.get(field_name)
        if previous is None:
            return True
        if previous.value != belief.value or previous.source != belief.source:
            return True
    return False


def _load_thread_locked(db, *, thread_id, user_id: int) -> Thread | None:
    return db.scalar(
        select(Thread)
        .where(and_(Thread.id == UUID(str(thread_id)), Thread.user_id == user_id, Thread.kind == "home"))
        .with_for_update()
    )


def _skip_error_reply(exc: HTTPException) -> str:
    detail = exc.detail if isinstance(exc.detail, dict) else {}
    code = str(detail.get("code") or "")
    if code == "plan_already_active":
        return "你已经有激活计划了，可以先按当前计划学习。"
    if code == "llm_unavailable":
        return "计划正在生成中，请稍后查看。"
    if code == "home_thread_not_found":
        return "我暂时找不到首页会话，请刷新后再试。"
    return "暂时无法生成计划，请稍后再试。"
