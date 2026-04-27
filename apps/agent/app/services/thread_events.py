from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.time import now_utc
from app.models import Message, Thread, ThreadEvent
from app.orchestrator.nodes.guard import validate_card_patch, validate_message_content


@dataclass(frozen=True)
class LocatedCard:
    message: Message
    card: dict


@dataclass(frozen=True)
class StreamEvent:
    seq: int
    event_name: str
    payload: dict


CARD_INTRO_FALLBACK_BY_TYPE = {
    "plan_card": "我把学习计划整理成卡片了，你可以先看安排，再决定下一步。",
    "question_card": "下一题我放在下面了，先看题干，再决定怎么下手。",
    "practice_question": "下一题我放在下面了，先看题干，再决定怎么下手。",
    "review_question": "下一题我放在下面了，先看题干，再决定怎么下手。",
    "diagnostic_test": "先用这组诊断题摸一下当前薄弱点。",
    "session_summary": "这轮结果我整理成卡片了，先看关键反馈。",
    "practice_summary": "这轮结果我整理成卡片了，先看关键反馈。",
    "review_summary": "这轮结果我整理成卡片了，先看关键反馈。",
    "concept_explanation_card": "我把这个知识点整理成卡片了，先看核心解释。",
    "wrong_book_card": "这是错题复习入口，先看今天最值得处理的部分。",
    "plan_adjustment_card": "我发现计划里有可以微调的地方，放在下面这张卡里。",
    "daily_retrospective": "今天的复盘我整理好了，先看这张总结卡。",
    "self_assessment": "先用这张卡快速标一下你的基础情况。",
}
CARD_INTRO_FALLBACK_DEFAULT = "我把相关内容整理成卡片了，先看下面这一组。"


def iter_card_parts(message: Message):
    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "card":
            yield part


def card_intro_text_for_content(content: list[dict]) -> str:
    cards = [part for part in content if isinstance(part, dict) and part.get("type") == "card"]
    if len(cards) != 1:
        return CARD_INTRO_FALLBACK_DEFAULT
    card_type = str(cards[0].get("card_type") or "")
    return CARD_INTRO_FALLBACK_BY_TYPE.get(card_type, CARD_INTRO_FALLBACK_DEFAULT)


def with_card_intro_text(content: list[dict]) -> list[dict]:
    parts = list(content or [])
    has_card = any(isinstance(part, dict) and part.get("type") == "card" for part in parts)
    has_text = any(isinstance(part, dict) and part.get("type") == "text" for part in parts)
    if not has_card or has_text:
        return parts
    return [{"type": "text", "text": card_intro_text_for_content(parts)}, *parts]


def build_message_events(*, message_id: str, role: str, content: list[dict]) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = [("message.start", {"message_id": message_id, "role": role})]
    for index, part in enumerate(content):
        part_type = part.get("type")
        if part_type == "card":
            events.append(("content.delta", {"index": index, "type": "card", "card": part}))
        elif part_type == "chips":
            events.append(("content.delta", {"index": index, "type": "chips", "chips": part}))
        else:
            events.append(("content.delta", {"index": index, "type": "text", "text_delta": str(part.get("text") or "")}))
    events.append(("message.end", {"message_id": message_id, "stop_reason": "complete"}))
    return events


def build_chips_part(suggestions: list[dict], *, chip_set_id: str | None = None) -> dict:
    part: dict = {"type": "chips", "suggestions": suggestions}
    if chip_set_id:
        part["chip_set_id"] = chip_set_id
    return part


def emit_assistant_message(
    db: Session,
    *,
    thread: Thread,
    content: list[dict],
    meta: dict | None = None,
) -> list[StreamEvent]:
    content = with_card_intro_text(content)
    validate_message_content(content)
    message_id = uuid4()
    message = Message(
        id=message_id,
        thread_id=thread.id,
        user_id=int(thread.user_id),
        role="assistant",
        content=content,
        meta=meta or {},
    )
    db.add(message)

    next_seq = int(thread.last_event_seq or 0)
    events: list[StreamEvent] = []
    for event_name, payload in build_message_events(message_id=str(message_id), role="assistant", content=content):
        next_seq += 1
        db.add(
            ThreadEvent(
                thread_id=thread.id,
                seq=next_seq,
                message_id=message_id,
                event_name=event_name,
                payload=payload,
            )
        )
        events.append(StreamEvent(seq=next_seq, event_name=event_name, payload=payload))

    thread.last_event_seq = next_seq
    db.flush()
    return events


def merge_card_patch(card: dict, patch: dict) -> dict:
    next_card = {**card}
    for key, value in patch.items():
        if key == "payload" and isinstance(value, dict):
            current_payload = next_card.get("payload")
            if not isinstance(current_payload, dict):
                current_payload = {}
            next_card["payload"] = {**current_payload, **value}
            continue
        next_card[key] = value
    return next_card


def patch_message_card(message: Message, *, card_id: UUID, patch: dict) -> dict:
    card_id_text = str(card_id)
    next_content = []
    patched_card: dict | None = None
    original_card: dict | None = None

    for part in message.content or []:
        if isinstance(part, dict) and part.get("type") == "card" and str(part.get("card_id") or "") == card_id_text:
            original_card = part
            patched_card = merge_card_patch(part, patch)
            next_content.append(patched_card)
        else:
            next_content.append(part)

    if patched_card is None or original_card is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "card_not_found", "卡片不存在或不属于当前用户")

    validate_card_patch(original_card, patch)
    message.content = next_content
    return patched_card


def append_card_update_event(db: Session, *, message: Message, card_id: UUID, patch: dict) -> None:
    thread = db.scalar(select(Thread).where(Thread.id == message.thread_id).with_for_update())
    if thread is None:
        raise api_error(status.HTTP_404_NOT_FOUND, "card_not_found", "卡片所属线程不存在")

    next_seq = int(thread.last_event_seq or 0) + 1
    db.add(
        ThreadEvent(
            thread_id=thread.id,
            seq=next_seq,
            message_id=message.id,
            event_name="card.update",
            payload={"card_id": str(card_id), "patch": patch, "updated_at": now_utc().isoformat()},
        )
    )
    thread.last_event_seq = next_seq
    db.flush()


def find_owned_card(db: Session, *, user_id: int, card_id: UUID) -> LocatedCard:
    card_id_text = str(card_id)
    messages = db.scalars(
        select(Message)
        .where(Message.user_id == user_id)
        .order_by(Message.created_at.asc())
        .with_for_update()
    ).all()
    for message in messages:
        for part in iter_card_parts(message):
            if str(part.get("card_id") or "") == card_id_text:
                return LocatedCard(message=message, card=part)

    raise api_error(status.HTTP_404_NOT_FOUND, "card_not_found", "卡片不存在或不属于当前用户")


def find_latest_card_by_type(db: Session, *, user_id: int, card_type: str) -> LocatedCard | None:
    messages = db.scalars(
        select(Message)
        .where(Message.user_id == user_id)
        .order_by(Message.created_at.desc())
        .with_for_update()
    ).all()
    for message in messages:
        for part in reversed(message.content or []):
            if isinstance(part, dict) and part.get("type") == "card" and part.get("card_type") == card_type:
                return LocatedCard(message=message, card=part)
    return None
