from __future__ import annotations

import json
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import and_, select

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Message, SelfAssessment, Thread
from app.prompts import load_prompt
from app.services import deepseek
from app.services.diagnostic_service import build_diagnostic_card
from app.services.handlers.self_assessment import apply_partial_self_assessment
from app.services.onboarding_service import derive_onboarding_stage
from app.services.plan_service import ensure_skip_to_plan_card, submit_plan_generation
from app.services.thread_events import build_chips_part, emit_assistant_message


ONBOARDING_CHIP_SETS = {
    "confirm_408": [
        {"id": "confirm_408_yes", "label": "是,考 408", "value": "是,我要准备考研 408"},
        {"id": "confirm_408_no", "label": "不是,其他方向", "value": "不是,我有其他学习目标"},
    ],
    "level_math_eng": [
        {"id": "level_math_eng_none", "label": "零基础", "value": "数据结构和计算机组成我基本零基础"},
        {"id": "level_math_eng_basic", "label": "学过但忘得差不多", "value": "数据结构和计算机组成学过但忘得差不多"},
        {"id": "level_math_eng_intermediate", "label": "有点基础", "value": "数据结构和计算机组成有点基础"},
        {"id": "level_math_eng_advanced", "label": "比较熟", "value": "数据结构和计算机组成比较熟"},
    ],
    "level_co_os_cn": [
        {"id": "level_prof_none", "label": "零基础", "value": "操作系统和计算机网络我基本零基础"},
        {"id": "level_prof_basic", "label": "学过但忘得差不多", "value": "操作系统和计算机网络学过但忘得差不多"},
        {"id": "level_prof_intermediate", "label": "有点基础", "value": "操作系统和计算机网络有点基础"},
        {"id": "level_prof_advanced", "label": "比较熟", "value": "操作系统和计算机网络比较熟"},
    ],
    "skip_or_diag": [
        {"id": "start_diagnostic", "label": "开始 8 题诊断", "value": "开始 8 题诊断"},
        {"id": "skip_to_plan", "label": "跳过,先给我计划", "value": "跳过诊断,先给我计划"},
    ],
}


class OnboardingSlotDelta(BaseModel):
    model_config = ConfigDict(extra="ignore")

    section: Literal["DS", "CO", "OS", "CN"]
    level: Literal["none", "basic", "intermediate", "advanced"]
    notes: str | None = Field(default=None, max_length=200)


class OnboardingTurnResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    reply_text: str = Field(min_length=1, max_length=400)
    target_intent: Literal["confirm_408", "fill_sections", "skip_to_plan", "out_of_scope", "clarify"]
    slots: list[OnboardingSlotDelta] = Field(default_factory=list)
    next_chip_set: Literal["confirm_408", "level_math_eng", "level_co_os_cn", "skip_or_diag", "none"] = "none"
    ready_for_diagnostic: bool = False
    declined_408: bool = False


def _message_text(message: Message | None) -> str:
    if message is None:
        return ""
    chunks: list[str] = []
    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "text":
            chunks.append(str(part.get("text") or ""))
    return "".join(chunks).strip()


def _load_recent_history(db, *, thread_id, limit: int = 6) -> list[dict]:
    rows = db.scalars(
        select(Message)
        .where(and_(Message.thread_id == thread_id, Message.role.in_(("user", "assistant"))))
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit)
    ).all()
    return [{"role": row.role, "text": _message_text(row)} for row in reversed(rows)]


def _load_self_assessment_rows(db, *, user_id: int) -> list[dict]:
    rows = db.scalars(
        select(SelfAssessment).where(
            and_(
                SelfAssessment.user_id == user_id,
                SelfAssessment.exam_code == SELF_ASSESSMENT_EXAM_CODE,
            )
        )
    ).all()
    order = {section: index for index, section in enumerate(SECTIONS)}
    return [
        {"section": row.section, "level": row.self_level, "notes": row.notes}
        for row in sorted(rows, key=lambda item: order.get(item.section, 99))
    ]


def _fallback_result() -> OnboardingTurnResult:
    return OnboardingTurnResult(
        reply_text="我没太听明白,你能再说一次吗?",
        target_intent="clarify",
        next_chip_set="confirm_408",
    )


def _user_text_long_enough(user_text: str) -> bool:
    return len("".join(str(user_text or "").split())) >= 6


def _build_llm_messages(*, prompt_body: str, stage_name: str, existing_slots: list[dict], history: list[dict], user_text: str) -> list[dict]:
    return [
        {"role": "system", "content": prompt_body},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "stage": stage_name,
                    "already_filled_sections": existing_slots,
                    "conversation_history": history,
                    "user_turn_text": user_text,
                },
                ensure_ascii=False,
            ),
        },
    ]


def _skip_error_reply(exc: HTTPException) -> str:
    detail = exc.detail if isinstance(exc.detail, dict) else {}
    code = str(detail.get("code") or "")
    if code == "plan_already_active":
        return "你已经有激活计划了,可以先按当前计划学习。"
    if code == "llm_unavailable":
        return "计划正在生成中,请稍后查看。"
    if code == "home_thread_not_found":
        return "我暂时找不到首页会话,请刷新后再试。"
    return "暂时无法生成计划,请稍后再试。"


async def run_onboarding_turn(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        stage = derive_onboarding_stage(db, user_id=user_id)
        history = _load_recent_history(db, thread_id=thread_id, limit=6)
        existing_slots = _load_self_assessment_rows(db, user_id=user_id)
        user_message = db.get(Message, UUID(str(user_message_id)))
        user_text = _message_text(user_message)
        _prompt_meta, prompt_body = load_prompt("onboarding_dialog.md")
        messages = _build_llm_messages(
            prompt_body=prompt_body,
            stage_name=stage.name,
            existing_slots=existing_slots,
            history=history,
            user_text=user_text,
        )

    try:
        raw = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.2,
        )
        parsed = OnboardingTurnResult.model_validate(raw)
    except (deepseek.DeepSeekError, ValidationError):
        parsed = _fallback_result()

    post_commit = None
    with SessionLocal() as db:
        try:
            thread = db.scalar(
                select(Thread)
                .where(and_(Thread.id == thread_id, Thread.user_id == user_id, Thread.kind == "home"))
                .with_for_update()
            )
            if thread is None:
                db.rollback()
                return

            if parsed.slots and not parsed.declined_408 and _user_text_long_enough(user_text):
                apply_partial_self_assessment(db, user_id=user_id, deltas=parsed.slots)

            content: list[dict] = [{"type": "text", "text": parsed.reply_text}]
            if parsed.next_chip_set != "none":
                content.append(
                    build_chips_part(
                        ONBOARDING_CHIP_SETS[parsed.next_chip_set],
                        chip_set_id=f"onboarding_{parsed.next_chip_set}",
                    )
                )
            emit_assistant_message(db, thread=thread, content=content)

            refreshed = derive_onboarding_stage(db, user_id=user_id)
            if parsed.target_intent == "skip_to_plan":
                try:
                    _plan_card, card_id, generation_id = ensure_skip_to_plan_card(db, user_id=user_id)
                    post_commit = lambda: submit_plan_generation(
                        user_id=user_id,
                        card_id=card_id,
                        generation_id=generation_id,
                        diagnostic_test_id=None,
                    )
                except HTTPException as exc:
                    emit_assistant_message(db, thread=thread, content=[{"type": "text", "text": _skip_error_reply(exc)}])
            elif (refreshed.name == "diagnostic" or parsed.ready_for_diagnostic) and refreshed.has_self_assessment:
                emit_assistant_message(db, thread=thread, content=[build_diagnostic_card(db, user_id=user_id)])

            db.commit()
        except Exception:
            db.rollback()
            raise

    if post_commit is not None:
        post_commit()
