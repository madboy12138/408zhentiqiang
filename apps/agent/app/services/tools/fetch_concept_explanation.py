from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.cards.concept_explanation_card import build_concept_explanation_card
from app.core.config import settings
from app.services.alignment_service import compute_alignment
from app.services.concept_service import fetch_or_generate_concept_explanation
from app.services.syllabus_service import point_by_id
from app.services.tools import ToolContext, ToolError, register_tool


class FetchConceptExplanationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    point_id: str = Field(..., max_length=64)
    force_refresh: bool = False


@register_tool(
    name="fetch_concept_explanation",
    schema=FetchConceptExplanationArgs,
    description="按 408 point_id 获取或生成 3-5 段 Markdown 概念讲解，并把概念卡加入当前 inline 时间线。",
    is_side_effect=True,
    timeout_seconds=float(settings.concept_explanation_tool_timeout_seconds),
)
def execute(
    db: Session,
    *,
    caller_user_id: int,
    arguments: dict,
    emit_card_part,
    tool_context: ToolContext,
) -> dict:
    args = FetchConceptExplanationArgs.model_validate(arguments)
    point = point_by_id(args.point_id)
    if point is None:
        raise ToolError("unknown_point_id", f"point_id {args.point_id!r} 不在 408 大纲内")
    if tool_context.last_intent_type is None:
        tool_context.note_side_effect("fetch_without_classify")
    elif tool_context.last_intent_point_ids and args.point_id not in tool_context.last_intent_point_ids:
        tool_context.note_side_effect(f"fetch_point_mismatch:{args.point_id}")

    explanation, cached = fetch_or_generate_concept_explanation(
        db,
        point=point,
        force_refresh=bool(args.force_refresh),
    )
    alignment = compute_alignment(db, user_id=caller_user_id, point_ids=[args.point_id])
    raw_text = str(tool_context.raw_user_text or "").strip()
    origin_label = f"用户直接请求：{raw_text[:80]}" if raw_text else "用户直接请求概念讲解"
    card = build_concept_explanation_card(
        explanation=explanation,
        alignment="pending",
        in_today_plan=alignment == "aligned",
        origin={"type": None, "refs": [], "label": origin_label},
    )
    emit_card_part(card)
    tool_context.remember_concept_card(card_id=card["card_id"], alignment=alignment)
    tool_context.note_side_effect(f"concept_card_part_emitted:{card['card_id']}")
    return {
        "concept_explanation_id": str(explanation.id) if explanation.is_shared else None,
        "point_id": explanation.point_id,
        "point_name": explanation.point_name,
        "subject": explanation.subject,
        "alignment": alignment,
        "is_shared": bool(explanation.is_shared),
        "cached": bool(cached),
        "explanation_summary": explanation.explanation_md[:200],
    }
