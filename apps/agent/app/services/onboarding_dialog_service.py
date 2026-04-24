from __future__ import annotations

import json
from typing import Any, Literal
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


TARGET_INTENTS = {"confirm_408", "fill_sections", "skip_to_plan", "out_of_scope", "clarify"}
NEXT_CHIP_SETS = {"confirm_408", "level_math_eng", "level_co_os_cn", "skip_or_diag", "none"}
LEVELS = {"none", "basic", "intermediate", "advanced"}
SECTION_ALIASES = {
    "DS": ("ds", "数据结构", "data structure", "datastructure"),
    "CO": ("co", "计组", "计算机组成", "组成原理", "computer organization", "computerorganization"),
    "OS": ("os", "操作系统", "operating system", "operatingsystem"),
    "CN": ("cn", "计网", "计算机网络", "computer network", "computernetwork"),
}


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


def _split_tokens(value: str) -> set[str]:
    normalized = value.lower()
    for separator in ("，", ",", "。", ".", "、", "/", "\\", ":", "：", ";", "；", "(", ")", "（", "）", "-", "_", "\n", "\t"):
        normalized = normalized.replace(separator, " ")
    return {token for token in normalized.split() if token}


def _clean_text(value: Any, *, max_length: int) -> str:
    text = str(value or "").strip()
    return text[:max_length]


def _sections_from_text(value: Any) -> list[str]:
    text = str(value or "").strip()
    if not text:
        return []

    normalized = text.upper().replace(" ", "").replace("_", "")
    if normalized in SECTIONS:
        return [normalized]

    tokens = _split_tokens(text)
    sections: list[str] = []
    for section, aliases in SECTION_ALIASES.items():
        for alias in aliases:
            alias_text = alias.lower()
            if alias_text.isascii():
                if alias_text in tokens or alias_text.replace(" ", "") in tokens:
                    sections.append(section)
                    break
            elif alias_text in text.lower():
                sections.append(section)
                break
    return sections


def _normalize_level(value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None

    normalized = text.lower().replace(" ", "").replace("_", "")
    if normalized in LEVELS:
        return normalized

    if any(marker in text for marker in ("零", "没学", "未学", "不会", "无基础", "完全不懂")) or normalized in {"zero", "no", "none"}:
        return "none"
    if any(marker in text for marker in ("比较熟", "熟练", "熟悉", "扎实", "很好", "较强")) or normalized in {"advanced", "strong"}:
        return "advanced"
    if any(marker in text for marker in ("有点", "一般", "中等", "还行", "掌握一些")) or normalized in {"intermediate", "medium"}:
        return "intermediate"
    if any(marker in text for marker in ("基础", "忘", "薄弱", "弱", "学过", "初级")) or normalized in {"basic", "weak"}:
        return "basic"
    return None


def _normalize_slot_notes(value: Any) -> str | None:
    text = _clean_text(value, max_length=200)
    return text or None


def _normalize_slot_item(item: Any) -> list[dict]:
    if not isinstance(item, dict):
        return _infer_slots_from_text(str(item or ""))

    section_raw = item.get("section") or item.get("subject") or item.get("name")
    level_raw = item.get("level") or item.get("self_level") or item.get("value")
    notes_raw = item.get("notes") or item.get("note") or item.get("reason")
    sections = _sections_from_text(section_raw)
    level = _normalize_level(level_raw) or _normalize_level(notes_raw)
    if not sections or level is None:
        return []
    notes = _normalize_slot_notes(notes_raw)
    return [{"section": section, "level": level, "notes": notes} for section in sections]


def _normalize_slots(raw_slots: Any) -> list[dict]:
    slots: list[dict] = []
    if isinstance(raw_slots, list):
        for item in raw_slots:
            slots.extend(_normalize_slot_item(item))
    elif isinstance(raw_slots, dict):
        if {"section", "subject", "name", "level", "self_level", "value"} & set(raw_slots.keys()):
            slots.extend(_normalize_slot_item(raw_slots))
        else:
            for key, value in raw_slots.items():
                sections = _sections_from_text(key)
                if not sections:
                    continue
                if isinstance(value, dict):
                    level_raw = value.get("level") or value.get("self_level") or value.get("value")
                    notes_raw = value.get("notes") or value.get("note") or value.get("reason")
                else:
                    level_raw = value
                    notes_raw = None
                level = _normalize_level(level_raw)
                if level is None:
                    continue
                notes = _normalize_slot_notes(notes_raw)
                slots.extend({"section": section, "level": level, "notes": notes} for section in sections)
    elif isinstance(raw_slots, str):
        slots.extend(_infer_slots_from_text(raw_slots))

    deduped: dict[str, dict] = {}
    for slot in slots:
        if slot["section"] in SECTIONS:
            deduped[slot["section"]] = slot
    return [deduped[section] for section in SECTIONS if section in deduped]


def _infer_slots_from_text(text: str) -> list[dict]:
    inferred: dict[str, dict] = {}
    fragment_source = text
    for separator in ("，", ",", "。", ".", "；", ";", "\n"):
        fragment_source = fragment_source.replace(separator, "\n")
    for fragment in (part.strip() for part in fragment_source.split("\n")):
        if not fragment:
            continue
        level = _normalize_level(fragment)
        if level is None:
            continue
        for section in _sections_from_text(fragment):
            inferred[section] = {
                "section": section,
                "level": level,
                "notes": _normalize_slot_notes(fragment),
            }
    if inferred:
        return [inferred[section] for section in SECTIONS if section in inferred]

    level = _normalize_level(text)
    if level is None:
        return []
    sections = _sections_from_text(text)
    if not sections and any(marker in text for marker in ("四门", "四科", "全科", "都")):
        sections = list(SECTIONS)
    notes = _normalize_slot_notes(text)
    return [{"section": section, "level": level, "notes": notes} for section in sections]


def _filled_sections(existing_slots: list[dict], slots: list[dict]) -> set[str]:
    filled: set[str] = set()
    for item in existing_slots:
        section = item.get("section") if isinstance(item, dict) else None
        if section in SECTIONS:
            filled.add(section)
    for slot in slots:
        section = slot.get("section")
        if section in SECTIONS:
            filled.add(section)
    return filled


def _merge_slots(raw_slots: list[dict], text_slots: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}
    for slot in raw_slots:
        section = slot.get("section")
        if section in SECTIONS:
            merged[section] = slot
    for slot in text_slots:
        section = slot.get("section")
        if section not in SECTIONS:
            continue
        existing = merged.get(section, {})
        next_slot = {**existing, **slot}
        if existing.get("notes"):
            next_slot["notes"] = existing["notes"]
        merged[section] = next_slot
    return [merged[section] for section in SECTIONS if section in merged]


def _normalize_target_intent(raw_intent: Any, *, user_text: str, slots: list[dict], declined_408: bool) -> str:
    intent = str(raw_intent or "").strip()
    if intent in TARGET_INTENTS:
        return intent
    if declined_408:
        return "out_of_scope"
    if "跳过" in user_text or ("直接" in user_text and "计划" in user_text):
        return "skip_to_plan"
    if intent in {"self_assessment", "assessment", "onboarding", "collect_slots"}:
        return "fill_sections" if slots else "confirm_408"
    if slots:
        return "fill_sections"
    if "408" in user_text or "考研" in user_text:
        return "confirm_408"
    return "clarify"


def _normalize_next_chip_set(raw_chip_set: Any, *, intent: str, filled_sections: set[str]) -> str:
    chip_set = str(raw_chip_set or "").strip()
    if intent in {"skip_to_plan", "out_of_scope"}:
        return "none"
    if len(filled_sections) >= len(SECTIONS):
        return "skip_or_diag"
    if chip_set in NEXT_CHIP_SETS:
        return chip_set
    if intent == "clarify":
        return "confirm_408"
    if {"DS", "CO"}.issubset(filled_sections):
        return "level_co_os_cn"
    return "level_math_eng"


def _normalize_reply_text(raw_reply_text: str, *, intent: str, filled_sections: set[str], next_chip_set: str) -> str:
    if intent == "skip_to_plan":
        return "好的，我们直接进入计划阶段。"
    if next_chip_set == "skip_or_diag" and len(filled_sections) >= len(SECTIONS):
        return "好的，基础信息够了。可以开始 8 题诊断，也可以先看计划。"
    return raw_reply_text


def normalize_onboarding_turn_result(raw: Any, *, user_text: str, existing_slots: list[dict]) -> OnboardingTurnResult:
    if not isinstance(raw, dict):
        return _fallback_result()

    reply_text = _clean_text(raw.get("reply_text"), max_length=400)
    if not reply_text:
        return _fallback_result()

    declined_408 = bool(raw.get("declined_408"))
    raw_slots = _normalize_slots(raw.get("slots"))
    text_slots = _infer_slots_from_text(user_text)
    slots = _merge_slots(raw_slots, text_slots)
    target_intent = _normalize_target_intent(
        raw.get("target_intent"),
        user_text=user_text,
        slots=slots,
        declined_408=declined_408,
    )
    filled_sections = _filled_sections(existing_slots, slots)
    next_chip_set = _normalize_next_chip_set(raw.get("next_chip_set"), intent=target_intent, filled_sections=filled_sections)
    reply_text = _normalize_reply_text(
        reply_text,
        intent=target_intent,
        filled_sections=filled_sections,
        next_chip_set=next_chip_set,
    )
    return OnboardingTurnResult.model_validate(
        {
            "reply_text": reply_text,
            "target_intent": target_intent,
            "slots": slots,
            "next_chip_set": next_chip_set,
            "ready_for_diagnostic": bool(raw.get("ready_for_diagnostic")) or len(filled_sections) >= len(SECTIONS),
            "declined_408": declined_408,
        }
    )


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
        parsed = normalize_onboarding_turn_result(raw, user_text=user_text, existing_slots=existing_slots)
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

            if parsed.slots and not parsed.declined_408:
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

                    def submit_pending_plan_generation() -> None:
                        submit_plan_generation(
                            user_id=user_id,
                            card_id=card_id,
                            generation_id=generation_id,
                            diagnostic_test_id=None,
                        )

                    post_commit = submit_pending_plan_generation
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
