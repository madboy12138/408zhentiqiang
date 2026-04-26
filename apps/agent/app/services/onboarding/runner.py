"""B+ Onboarding 主入口：run_onboarding_turn。

设计：artifacts/onboarding-llm-experiment/B_plus_design.md §9

流程：
  load state
    → LLM #1 extraction (失败 → empty)
    → apply_extraction (纯 Python FSM)
    → 持久化 state
    → 若 next_stage = FREEFORM_ESCAPE → LLM #3 freeform，return
    → LLM #2 reply (失败 → 模板)
    → emit assistant message + 终态卡片 (诊断 / 计划)
"""

from __future__ import annotations

import logging
from typing import Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, select

from app.db.session import SessionLocal
from app.models import Message, Thread, UserProfile
from app.services.diagnostic_service import build_diagnostic_card
from app.services.handlers.self_assessment import apply_partial_self_assessment
from app.services.onboarding.extraction import call_extraction_llm
from app.services.onboarding.freeform import call_freeform_llm
from app.services.onboarding.reply import call_reply_llm, compose_template_reply
from app.services.onboarding.rules import (
    StateTransition,
    apply_extraction,
    auto_filled_field_names,
    merged_profile_updates,
    merged_section_updates,
)
from app.services.onboarding.stage import OnboardingStage
from app.services.onboarding.state import OnboardingState, load_state, persist_meta
from app.services.onboarding.time_context import build_time_context, today_shanghai
from app.services.plan import ensure_skip_to_plan_card, submit_plan_generation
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


def _upsert_user_profile_from_transition(
    db,
    *,
    user_id: int,
    transition: StateTransition,
) -> Optional[dict]:
    """把 transition.committed + auto_filled 的 profile 字段写进 UserProfile 表。

    返回 exam_year 变更信息（供 hook 用），无变更返回 None。
    """
    profile_updates = merged_profile_updates(transition)
    if not profile_updates:
        return None

    profile = db.get(UserProfile, user_id)
    old_exam_year = profile.exam_year if profile is not None else None
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        db.flush()

    for key, value in profile_updates.items():
        if value is None:
            continue
        setattr(profile, key, value)

    new_exam_year = profile.exam_year
    if (
        old_exam_year is not None
        and new_exam_year is not None
        and int(old_exam_year) != int(new_exam_year)
    ):
        return {"old_exam_year": int(old_exam_year), "new_exam_year": int(new_exam_year)}
    return None


def _persist_sections(db, *, user_id: int, transition: StateTransition) -> None:
    section_updates = merged_section_updates(transition)
    if not section_updates:
        return
    deltas = [
        {"section": section, "level": level, "notes": None}
        for section, level in section_updates.items()
    ]
    apply_partial_self_assessment(db, user_id=user_id, deltas=deltas)


def _persist_audit(db, *, user_id: int, transition: StateTransition, prior_state: OnboardingState) -> None:
    """把 transition 的 auto_filled、propose 池、跨轮 reject 跟踪写进 onboarding_meta。"""
    new_auto_fields = auto_filled_field_names(transition)
    merged_audit = list(prior_state.auto_filled_fields)
    for fname in new_auto_fields:
        if fname not in merged_audit:
            merged_audit.append(fname)

    pending = transition.pending_propose

    # 计算下一轮要看的 recently_rejected：(prior - 本轮已修复) ∪ 本轮新 rejected
    prior_rejected = set(prior_state.recently_rejected_fields or [])
    fixed_this_turn: set[str] = set()
    if (transition.committed.get("sections") or transition.auto_filled.get("sections")):
        fixed_this_turn.add("section")
    profile_resolved = set((transition.committed.get("profile") or {}).keys()) | set(
        (transition.auto_filled.get("profile") or {}).keys()
    )
    fixed_this_turn |= profile_resolved
    new_rejected_names = {fname for fname, _ in (transition.rejected or [])}
    next_recently_rejected = sorted((prior_rejected - fixed_this_turn) | new_rejected_names)

    persist_meta(
        db,
        user_id=user_id,
        auto_filled_fields=merged_audit,
        pending_propose=pending,
        recently_rejected_fields=next_recently_rejected,
    )


async def run_onboarding_turn(*, thread_id, user_id: int, user_message_id) -> None:
    try:
        return await _run_onboarding_turn_impl(
            thread_id=thread_id, user_id=user_id, user_message_id=user_message_id
        )
    except Exception:
        logger.exception("[B+] run_onboarding_turn failed")
        raise


async def _run_onboarding_turn_impl(*, thread_id, user_id: int, user_message_id) -> None:
    # ---- 1. load state + 用户输入 ----
    with SessionLocal() as db:
        state = load_state(db, user_id=user_id)
        user_message = db.get(Message, UUID(str(user_message_id)))
        user_text = _message_text(user_message)

    if not user_text:
        # 没有有效输入，啥也不做（防御性）
        return

    # 整轮共享一份 today + time_context，避免不同 LLM/FSM 看到不同的"今天"。
    today = today_shanghai()
    time_context = build_time_context(today)

    # ---- 2. LLM #1: extraction ----
    extraction = await call_extraction_llm(state, user_text, time_context=time_context)

    # ---- 3. FSM apply_extraction（纯 Python） ----
    transition = apply_extraction(state, extraction, today=today)

    # ---- 4. 处理 FREEFORM_ESCAPE 子流程（不改 state） ----
    if transition.next_stage == OnboardingStage.FREEFORM_ESCAPE:
        reply_text = await call_freeform_llm(
            state.current_stage, user_text, time_context=time_context
        )
        with SessionLocal() as db:
            thread = _load_thread_locked(db, thread_id=thread_id, user_id=user_id)
            if thread is None:
                return
            emit_assistant_message(
                db, thread=thread, content=[{"type": "text", "text": reply_text}]
            )
            db.commit()
        return

    # ---- 5. 持久化 state（committed + auto_filled） ----
    post_commit = None
    with SessionLocal() as db:
        try:
            thread = _load_thread_locked(db, thread_id=thread_id, user_id=user_id)
            if thread is None:
                db.rollback()
                return

            _persist_sections(db, user_id=user_id, transition=transition)
            exam_year_change = _upsert_user_profile_from_transition(
                db, user_id=user_id, transition=transition
            )
            _persist_audit(db, user_id=user_id, transition=transition, prior_state=state)

            # ---- 6. LLM #2: reply（在事务里调，但失败兜底走模板） ----
            # 注意：LLM 调用是 async，不能在事务里直接 await；改成先 commit state 再生成 reply。
            db.commit()
        except Exception:
            db.rollback()
            raise

    # 重新加载 state 让 reply 看到最新值
    with SessionLocal() as db:
        refreshed_state = load_state(db, user_id=user_id)

    reply_text = await call_reply_llm(
        refreshed_state, transition, user_text, time_context=time_context
    )

    # ---- 7. emit assistant message + 终态卡片 ----
    with SessionLocal() as db:
        try:
            thread = _load_thread_locked(db, thread_id=thread_id, user_id=user_id)
            if thread is None:
                db.rollback()
                return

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

            # 终态：发送对应卡片
            if transition.next_stage == OnboardingStage.DONE_PLAN:
                try:
                    _plan_card, card_id, generation_id = ensure_skip_to_plan_card(
                        db, user_id=user_id
                    )

                    def submit_pending_plan_generation() -> None:
                        submit_plan_generation(
                            user_id=user_id,
                            card_id=card_id,
                            generation_id=generation_id,
                            diagnostic_test_id=None,
                        )

                    post_commit = submit_pending_plan_generation
                except HTTPException as exc:
                    emit_assistant_message(
                        db,
                        thread=thread,
                        content=[
                            {"type": "text", "text": _skip_error_reply(exc)}
                        ],
                    )
            elif transition.next_stage == OnboardingStage.DONE_DIAGNOSTIC:
                emit_assistant_message(
                    db, thread=thread, content=[build_diagnostic_card(db, user_id=user_id)]
                )

            db.commit()
        except Exception:
            db.rollback()
            raise

    if post_commit is not None:
        post_commit()


def _load_thread_locked(db, *, thread_id, user_id: int) -> Thread | None:
    return db.scalar(
        select(Thread)
        .where(and_(Thread.id == thread_id, Thread.user_id == user_id, Thread.kind == "home"))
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
