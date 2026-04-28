"""Picture Model onboarding runner.

新链路：
  load_state
    -> Harvest LLM: candidate_slots
    -> Guard: 提交/待确认/丢弃
    -> Master LLM (tool-calling): 选 action + 写 reply 一次完成
    -> 后置 guardrail：master 误选时降级到 answer_only / generate_assumption_plan
    -> persist
    -> emit reply + 触发下游 plan / diagnostic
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
from app.services.onboarding.master import (
    FOCUS_TOPICS,
    MasterResult,
    call_master_llm,
    fallback_reply_for_action,
)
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
    recent_user_utterances = _recent_user_utterances(recent_turns, limit=2)

    candidate_slots = await call_harvest_llm(
        state,
        user_utterances=recent_user_utterances,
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
    plan_ready = is_ready_for_initial_plan(next_state)
    pending_field = next(iter(next_state.pending_proposals), None)
    avoid_topics = _avoid_topics(dialogue_meta, last_round_progress)

    master = await call_master_llm(
        next_state,
        recent_turns=recent_turns,
        time_context=time_context,
        dialogue_meta=dialogue_meta,
        avoid_topics=avoid_topics,
        pending_field=pending_field,
        plan_ready=plan_ready,
    )
    final_action, final_reply, final_last_topic = _enforce_action_guardrails(
        master,
        next_state=next_state,
        dialogue_meta=dialogue_meta,
        last_round_progress=last_round_progress,
        plan_ready=plan_ready,
        pending_field=pending_field,
        avoid_topics=avoid_topics,
        latest_user_text=user_text,
    )
    logger.warning(
        "[onboarding] master->action master=%s final=%s focus=%s avoid=%s ready_plan=%s pending=%s streak=%s",
        master.next_action,
        final_action,
        master.focus_topic,
        avoid_topics,
        plan_ready,
        list(next_state.pending_proposals.keys()),
        dialogue_meta.get("no_progress_streak"),
    )

    if final_action == "generate_assumption_plan":
        _inject_assumption_defaults(guard_result, state=next_state, today=today)
        next_state = _state_after_guard(state, guard_result)

    profile_beliefs = {**state.beliefs, **guard_result.belief_updates}
    next_dialogue_meta = _updated_dialogue_meta(
        current=dialogue_meta,
        previous_state=state,
        guard_result=guard_result,
        last_question_topic=final_last_topic,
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

            emit_assistant_message(
                db, thread=thread, content=[{"type": "text", "text": final_reply}]
            )

            if exam_year_change is not None:
                emit_exam_year_changed_hook(
                    db,
                    user_id=user_id,
                    thread=thread,
                    old_exam_year=exam_year_change["old_exam_year"],
                    new_exam_year=exam_year_change["new_exam_year"],
                )

            if final_action in {"generate_initial_plan", "generate_assumption_plan"}:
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
            elif final_action == "suggest_diagnostic":
                emit_assistant_message(
                    db, thread=thread, content=[build_diagnostic_card(db, user_id=user_id)]
                )

            db.commit()
        except Exception:
            db.rollback()
            raise

    if post_commit is not None:
        post_commit()


def _avoid_topics(dialogue_meta: dict, last_round_progress: dict[str, bool] | None) -> list[str]:
    if last_round_progress is None:
        return []
    last_topic = str(dialogue_meta.get("last_assistant_topic") or "").strip()
    if last_topic in FOCUS_TOPICS and not bool(last_round_progress.get(last_topic)):
        return [last_topic]
    return []


def _enforce_action_guardrails(
    master: MasterResult,
    *,
    next_state: OnboardingState,
    dialogue_meta: dict,
    last_round_progress: dict[str, bool],
    plan_ready: bool,
    pending_field: str | None,
    avoid_topics: list[str],
    latest_user_text: str,
) -> tuple[str, str, str | None]:
    """Master 选 action 的最后兜底校验。

    1) Master LLM 整体失败（fallback_used）→ 退回 deterministic policy，使用模板回复
    2) 状态不足却调 generate_initial_plan → 降级 generate_assumption_plan
    3) 状态不足却调 suggest_diagnostic → answer_only
    4) ask_light_question 选了 avoid_topics 里的话题或没填 focus → answer_only
    5) confirm_pending 但没有 pending_field → answer_only
    其它情况尊重 LLM 选择，使用其自然语言 reply。
    """

    if master.fallback_used:
        # Master LLM 调用整体失败，退回 deterministic policy 选 action + 模板回复
        from app.services.onboarding.policy import decide_next_action

        decision = decide_next_action(
            next_state,
            dialogue_meta=dialogue_meta,
            last_round_progress=last_round_progress,
            user_intent="casual",
            latest_user_text=latest_user_text,
        )
        last_topic = decision.focus_topic if decision.next_action == "ask_light_question" else None
        return (
            decision.next_action,
            fallback_reply_for_action(decision.next_action, decision.focus_topic),
            last_topic,
        )

    action = master.next_action
    reply = master.reply
    last_topic = master.last_question_topic

    # Streak 兜底：用户长时间不给信息时，policy 认为应当 generate_assumption_plan，
    # 即使 master 选了别的也强制降级（否则会出现"用户拒答 → master 还在追问"的死循环）。
    streak = int(dialogue_meta.get("no_progress_streak") or 0)
    streak_forces_assumption = (
        streak >= 1
        and not plan_ready
        and action not in {"generate_initial_plan", "generate_assumption_plan"}
    )
    if streak_forces_assumption:
        return "generate_assumption_plan", fallback_reply_for_action("generate_assumption_plan"), None

    if action == "generate_initial_plan" and not plan_ready:
        return "generate_assumption_plan", fallback_reply_for_action("generate_assumption_plan"), None
    if action == "suggest_diagnostic" and not plan_ready:
        return "answer_only", fallback_reply_for_action("answer_only"), None
    if action == "ask_light_question":
        if not master.focus_topic or master.focus_topic in avoid_topics:
            return "answer_only", fallback_reply_for_action("answer_only"), None
    if action == "confirm_pending" and not pending_field:
        return "answer_only", fallback_reply_for_action("answer_only"), None

    return action, reply, last_topic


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
