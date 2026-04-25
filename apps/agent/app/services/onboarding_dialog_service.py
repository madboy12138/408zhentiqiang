from __future__ import annotations

import json
import re
from typing import Any, Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import and_, select

from app.cards.self_assessment import SECTIONS, SELF_ASSESSMENT_EXAM_CODE
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Message, SelfAssessment, Thread, UserProfile
from app.prompts import load_prompt
from app.services import deepseek
from app.services.diagnostic_service import build_diagnostic_card
from app.services.handlers.self_assessment import apply_partial_self_assessment
from app.services.onboarding_service import derive_onboarding_stage
from app.services.plan import ensure_skip_to_plan_card, submit_plan_generation
from app.services.plan.dialog_hooks import emit_exam_year_changed_hook
from app.services.thread_events import build_chips_part, emit_assistant_message


ONBOARDING_CHIP_SETS = {
    "level_subjects": [
        {"id": "level_all_none", "label": "四科零基础", "value": "DS CO OS CN 四科基本零基础"},
        {"id": "level_ds_co_weak", "label": "DS/CO 薄弱", "value": "数据结构和计算机组成学过但忘得差不多，OS 和 CN 有点基础"},
        {"id": "level_os_cn_weak", "label": "OS/CN 薄弱", "value": "操作系统和计算机网络零基础，DS 和 CO 有点基础"},
        {"id": "level_all_basic", "label": "都有基础", "value": "四门专业课都有点基础"},
    ],
    "daily_minutes": [
        {"id": "daily_school", "label": "30/60 分钟", "value": "在校上课只挤时间，工作日 30 分钟，周末 60 分钟"},
        {"id": "daily_busy", "label": "120/240 分钟", "value": "课业较多或边工作边备考，工作日 120 分钟，周末 240 分钟"},
        {"id": "daily_fulltime", "label": "240/360 分钟", "value": "全职考研，工作日 240 分钟，周末 360 分钟"},
        {"id": "daily_second", "label": "360/480 分钟", "value": "二战脱产，工作日 360 分钟，周末 480 分钟"},
    ],
    "study_mode": [
        {"id": "mode_seq_ds", "label": "顺序 · DS", "value": "顺序模式，先主攻数据结构"},
        {"id": "mode_seq_co", "label": "顺序 · CO", "value": "顺序模式，先主攻计算机组成"},
        {"id": "mode_seq_os", "label": "顺序 · OS", "value": "顺序模式，先主攻操作系统"},
        {"id": "mode_seq_cn", "label": "顺序 · CN", "value": "顺序模式，先主攻计算机网络"},
        {"id": "mode_parallel", "label": "四科并行", "value": "并行模式，四科一起推进"},
        {"id": "mode_agent", "label": "你来判断", "value": "学习模式和主攻科由你根据我的情况判断"},
    ],
    "skip_or_diag": [
        {
            "id": "start_diagnostic",
            "label": "开始 8 题诊断",
            "value": "开始 8 题诊断",
            "description": "约 3 分钟，让计划更贴近你的薄弱点",
        },
        {
            "id": "skip_to_plan",
            "label": "跳过,先给我计划",
            "value": "跳过诊断,先给我计划",
            "description": "先看大致计划，之后仍可回来诊断",
        },
    ],
}


class OnboardingSlotDelta(BaseModel):
    model_config = ConfigDict(extra="ignore")

    section: Literal["DS", "CO", "OS", "CN"]
    level: Literal["none", "basic", "intermediate", "advanced"]
    notes: str | None = Field(default=None, max_length=200)


class OnboardingProfileDelta(BaseModel):
    model_config = ConfigDict(extra="ignore")

    daily_minutes_weekday: int | None = Field(default=None, ge=0, le=720)
    daily_minutes_weekend: int | None = Field(default=None, ge=0, le=720)
    learning_mode: Literal["sequential", "parallel"] | None = None
    primary_subject: Literal["DS", "CO", "OS", "CN"] | None = None
    exam_year: int | None = Field(default=None, ge=2026, le=2100)

    def has_any(self) -> bool:
        return any(
            value is not None
            for value in (
                self.daily_minutes_weekday,
                self.daily_minutes_weekend,
                self.learning_mode,
                self.primary_subject,
                self.exam_year,
            )
        )


class OnboardingTurnResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    reply_text: str = Field(min_length=1, max_length=400)
    target_intent: Literal["fill_sections", "fill_profile", "skip_to_plan", "start_diagnostic", "out_of_scope", "clarify"]
    slots: list[OnboardingSlotDelta] = Field(default_factory=list)
    profile: OnboardingProfileDelta = Field(default_factory=OnboardingProfileDelta)
    next_chip_set: Literal["level_subjects", "daily_minutes", "study_mode", "skip_or_diag", "none"] = "none"
    ready_for_diagnostic: bool = False
    declined_408: bool = False


TARGET_INTENTS = {"fill_sections", "fill_profile", "skip_to_plan", "start_diagnostic", "out_of_scope", "clarify"}
NEXT_CHIP_SETS = {"level_subjects", "daily_minutes", "study_mode", "skip_or_diag", "none"}
LEVELS = {"none", "basic", "intermediate", "advanced"}
SKIP_OR_DIAG_EXPLANATION = "8 题诊断大约 3 分钟，会让我更准确判断薄弱点；也可以先跳过看大致计划，之后随时回来诊断。"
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


def _load_profile(db, *, user_id: int) -> dict:
    profile = db.get(UserProfile, user_id)
    if profile is None:
        return {}
    return {
        "daily_minutes_weekday": profile.daily_minutes_weekday,
        "daily_minutes_weekend": profile.daily_minutes_weekend,
        "learning_mode": profile.learning_mode,
        "primary_subject": profile.primary_subject,
        "exam_year": profile.exam_year,
    }


def _fallback_result() -> OnboardingTurnResult:
    return OnboardingTurnResult(
        reply_text="我没太听明白,你能再说一次吗?",
        target_intent="clarify",
        next_chip_set="level_subjects",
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


def _normalize_exam_year(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value)
    match = re.search(r"20\d{2}", text)
    if match:
        return int(match.group(0))
    short_match = re.search(r"(?<!\d)(2[6-9]|[3-9]\d)\s*(?:届|考研)", text)
    if short_match:
        return 2000 + int(short_match.group(1))
    return None


def _daily_minutes_from_text(text: str) -> tuple[int, int] | None:
    if any(marker in text for marker in ("二战", "脱产")):
        return 360, 480
    if any(marker in text for marker in ("全职", "全天")):
        return 240, 360
    if any(marker in text for marker in ("工作", "课业较多", "课多", "忙")):
        return 120, 240
    if any(marker in text for marker in ("在校", "上课", "挤时间", "碎片")):
        return 30, 60
    pair_match = re.search(r"(\d{2,3})\s*/\s*(\d{2,3})", text)
    if pair_match:
        return int(pair_match.group(1)), int(pair_match.group(2))
    hour_match = re.search(r"(?:每天|一天|工作日)?\s*(\d(?:\.\d)?)\s*(?:小时|h)", text, re.IGNORECASE)
    if hour_match:
        minutes = int(float(hour_match.group(1)) * 60)
        return minutes, minutes
    if any(marker in text for marker in ("你定", "你来定", "默认", "随便", "都行")):
        return 240, 360
    return None


def _study_mode_from_text(text: str) -> tuple[str | None, str | None]:
    learning_mode = None
    if any(marker in text for marker in ("顺序", "一门一门", "先学", "主攻")):
        learning_mode = "sequential"
    elif any(marker in text for marker in ("并行", "四科一起", "一起推进", "同步")):
        learning_mode = "parallel"
    elif any(marker in text for marker in ("你判断", "你来判断", "你定", "默认", "随便", "都行")):
        learning_mode = "sequential"

    primary_subject = None
    if learning_mode == "sequential":
        for section in _sections_from_text(text):
            primary_subject = section
            break
        if primary_subject is None and any(marker in text for marker in ("你判断", "你来判断", "你定", "默认", "随便", "都行")):
            primary_subject = "DS"
    return learning_mode, primary_subject


def _normalize_profile_delta(raw: Any, *, user_text: str) -> OnboardingProfileDelta:
    data: dict[str, Any] = {}
    if isinstance(raw, dict):
        data.update(raw)
    minutes = _daily_minutes_from_text(user_text)
    if minutes is not None:
        data["daily_minutes_weekday"] = data.get("daily_minutes_weekday") or minutes[0]
        data["daily_minutes_weekend"] = data.get("daily_minutes_weekend") or minutes[1]
    learning_mode, primary_subject = _study_mode_from_text(user_text)
    if learning_mode is not None:
        data["learning_mode"] = data.get("learning_mode") or learning_mode
    if primary_subject is not None:
        data["primary_subject"] = data.get("primary_subject") or primary_subject
    exam_year = _normalize_exam_year(data.get("exam_year")) or _normalize_exam_year(user_text)
    if exam_year is not None:
        data["exam_year"] = exam_year
    return OnboardingProfileDelta.model_validate(data)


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


def _profile_after_delta(existing_profile: dict, profile: OnboardingProfileDelta) -> dict:
    merged = dict(existing_profile or {})
    delta = profile.model_dump(exclude_none=True)
    merged.update(delta)
    return merged


def _profile_missing(profile: dict) -> list[str]:
    missing = []
    if not profile.get("daily_minutes_weekday") or not profile.get("daily_minutes_weekend"):
        missing.append("daily_minutes")
    if not profile.get("learning_mode") or (profile.get("learning_mode") == "sequential" and not profile.get("primary_subject")):
        missing.append("study_mode")
    if not profile.get("exam_year"):
        missing.append("exam_year")
    return missing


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


def _message_chip_id(message: Message | None) -> str:
    meta = message.meta if message is not None and isinstance(message.meta, dict) else {}
    client = meta.get("client") if isinstance(meta.get("client"), dict) else {}
    return str(client.get("source_chip_id") or "").strip()


def _has_start_diagnostic_signal(user_text: str, *, source_chip_id: str = "") -> bool:
    if source_chip_id == "start_diagnostic":
        return True
    text = str(user_text or "").strip()
    return any(
        marker in text
        for marker in (
            "开始诊断",
            "开始 8 题诊断",
            "开始8题诊断",
            "8 题诊断",
            "8题诊断",
            "进入诊断",
            "做诊断",
        )
    )


def _has_skip_to_plan_signal(user_text: str, *, source_chip_id: str = "") -> bool:
    if source_chip_id == "skip_to_plan":
        return True
    return "跳过" in user_text or ("直接" in user_text and "计划" in user_text)


def _normalize_target_intent(
    raw_intent: Any,
    *,
    user_text: str,
    slots: list[dict],
    declined_408: bool,
    source_chip_id: str = "",
) -> str:
    intent = str(raw_intent or "").strip()
    if declined_408:
        return "out_of_scope"
    if _has_start_diagnostic_signal(user_text, source_chip_id=source_chip_id):
        return "start_diagnostic"
    if _has_skip_to_plan_signal(user_text, source_chip_id=source_chip_id):
        return "skip_to_plan"
    if intent in TARGET_INTENTS and intent not in {"skip_to_plan", "start_diagnostic"}:
        return intent
    if intent in {"self_assessment", "assessment", "onboarding", "collect_slots"}:
        return "fill_sections" if slots else "clarify"
    if intent in {"fill_daily_minutes", "fill_study_mode", "collect_profile"}:
        return "fill_profile"
    if slots:
        return "fill_sections"
    if _normalize_profile_delta({}, user_text=user_text).has_any():
        return "fill_profile"
    return "clarify"


def _normalize_next_chip_set(
    raw_chip_set: Any,
    *,
    intent: str,
    filled_sections: set[str],
    profile: dict,
) -> str:
    chip_set = str(raw_chip_set or "").strip()
    if intent in {"skip_to_plan", "start_diagnostic", "out_of_scope"}:
        return "none"
    missing_profile = _profile_missing(profile)
    if len(filled_sections) >= len(SECTIONS) and not missing_profile:
        return "skip_or_diag"
    if chip_set in NEXT_CHIP_SETS and chip_set not in {"skip_or_diag", "none"}:
        return chip_set
    if intent == "clarify":
        return "level_subjects"
    if len(filled_sections) < len(SECTIONS):
        return "level_subjects"
    if "daily_minutes" in missing_profile:
        return "daily_minutes"
    if "study_mode" in missing_profile:
        return "study_mode"
    if "exam_year" in missing_profile:
        return "none"
    return "skip_or_diag"


def _normalize_reply_text(raw_reply_text: str, *, intent: str, filled_sections: set[str], next_chip_set: str) -> str:
    if intent == "skip_to_plan":
        return "好的，我们直接进入计划阶段。"
    if next_chip_set == "skip_or_diag" and len(filled_sections) >= len(SECTIONS):
        if SKIP_OR_DIAG_EXPLANATION in raw_reply_text:
            return raw_reply_text
        available = max(0, 400 - len(SKIP_OR_DIAG_EXPLANATION) - 2)
        head = raw_reply_text[:available].rstrip()
        return f"{head}\n\n{SKIP_OR_DIAG_EXPLANATION}" if head else SKIP_OR_DIAG_EXPLANATION
    return raw_reply_text


def normalize_onboarding_turn_result(
    raw: Any,
    *,
    user_text: str,
    existing_slots: list[dict],
    existing_profile: dict | None = None,
    source_chip_id: str = "",
) -> OnboardingTurnResult:
    if not isinstance(raw, dict):
        return _fallback_result()

    reply_text = _clean_text(raw.get("reply_text"), max_length=400)
    if not reply_text:
        return _fallback_result()

    declined_408 = bool(raw.get("declined_408"))
    raw_slots = _normalize_slots(raw.get("slots"))
    text_slots = _infer_slots_from_text(user_text)
    slots = _merge_slots(raw_slots, text_slots)
    profile = _normalize_profile_delta(raw.get("profile") or raw, user_text=user_text)
    target_intent = _normalize_target_intent(
        raw.get("target_intent"),
        user_text=user_text,
        slots=slots,
        declined_408=declined_408,
        source_chip_id=source_chip_id,
    )
    filled_sections = _filled_sections(existing_slots, slots)
    merged_profile = _profile_after_delta(existing_profile or {}, profile)
    next_chip_set = _normalize_next_chip_set(
        raw.get("next_chip_set"),
        intent=target_intent,
        filled_sections=filled_sections,
        profile=merged_profile,
    )
    reply_text = _normalize_reply_text(
        reply_text,
        intent=target_intent,
        filled_sections=filled_sections,
        next_chip_set=next_chip_set,
    )
    ready_for_diagnostic = (
        (bool(raw.get("ready_for_diagnostic")) or len(filled_sections) >= len(SECTIONS))
        and not _profile_missing(merged_profile)
    )
    return OnboardingTurnResult.model_validate(
        {
            "reply_text": reply_text,
            "target_intent": target_intent,
            "slots": slots,
            "profile": profile.model_dump(exclude_none=True),
            "next_chip_set": next_chip_set,
            "ready_for_diagnostic": ready_for_diagnostic,
            "declined_408": declined_408,
        }
    )


def _build_llm_messages(
    *,
    prompt_body: str,
    stage_name: str,
    existing_slots: list[dict],
    existing_profile: dict,
    history: list[dict],
    user_text: str,
) -> list[dict]:
    return [
        {"role": "system", "content": prompt_body},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "stage": stage_name,
                    "already_filled_sections": existing_slots,
                    "user_profile": existing_profile,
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


def _upsert_user_profile(db, *, user_id: int, profile_delta: OnboardingProfileDelta) -> dict | None:
    if not profile_delta.has_any():
        return None
    profile = db.get(UserProfile, user_id)
    old_exam_year = profile.exam_year if profile is not None else None
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    for key, value in profile_delta.model_dump(exclude_none=True).items():
        setattr(profile, key, value)
    new_exam_year = profile.exam_year
    if old_exam_year is not None and new_exam_year is not None and int(old_exam_year) != int(new_exam_year):
        return {"old_exam_year": int(old_exam_year), "new_exam_year": int(new_exam_year)}
    return None


async def run_onboarding_turn(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        stage = derive_onboarding_stage(db, user_id=user_id)
        history = _load_recent_history(db, thread_id=thread_id, limit=6)
        existing_slots = _load_self_assessment_rows(db, user_id=user_id)
        existing_profile = _load_profile(db, user_id=user_id)
        user_message = db.get(Message, UUID(str(user_message_id)))
        user_text = _message_text(user_message)
        source_chip_id = _message_chip_id(user_message)
        _prompt_meta, prompt_body = load_prompt("onboarding_dialog.md")
        messages = _build_llm_messages(
            prompt_body=prompt_body,
            stage_name=stage.name,
            existing_slots=existing_slots,
            existing_profile=existing_profile,
            history=history,
            user_text=user_text,
        )

    try:
        raw = await deepseek.chat_completion_json(
            messages=messages,
            timeout_seconds=settings.onboarding_dialog_llm_timeout_seconds,
            temperature=0.2,
        )
        parsed = normalize_onboarding_turn_result(
            raw,
            user_text=user_text,
            existing_slots=existing_slots,
            existing_profile=existing_profile,
            source_chip_id=source_chip_id,
        )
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
            exam_year_change = None
            if not parsed.declined_408:
                exam_year_change = _upsert_user_profile(db, user_id=user_id, profile_delta=parsed.profile)

            content: list[dict] = [{"type": "text", "text": parsed.reply_text}]
            if parsed.next_chip_set != "none":
                content.append(
                    build_chips_part(
                        ONBOARDING_CHIP_SETS[parsed.next_chip_set],
                        chip_set_id=f"onboarding_{parsed.next_chip_set}",
                    )
                )
            emit_assistant_message(db, thread=thread, content=content)
            if exam_year_change is not None:
                emit_exam_year_changed_hook(
                    db,
                    user_id=user_id,
                    thread=thread,
                    old_exam_year=exam_year_change["old_exam_year"],
                    new_exam_year=exam_year_change["new_exam_year"],
                )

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
            elif parsed.target_intent == "start_diagnostic" and refreshed.has_self_assessment:
                emit_assistant_message(db, thread=thread, content=[build_diagnostic_card(db, user_id=user_id)])

            db.commit()
        except Exception:
            db.rollback()
            raise

    if post_commit is not None:
        post_commit()
