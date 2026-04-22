from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AdHocIntent, LearningActivity
from app.services.alignment_service import compute_alignment
from app.services.syllabus_service import valid_point_ids
from app.services.tools import ToolContext, ToolError, register_tool


class WriteLearningActivityArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["concept_explained"]
    point_ids: list[str] = Field(..., min_length=1, max_length=5)
    concept_explanation_id: UUID | None = None
    duration_ms: int = Field(default=0, ge=0, le=600_000)


def _now() -> datetime:
    return datetime.now(UTC)


@register_tool(
    name="write_learning_activity",
    schema=WriteLearningActivityArgs,
    description="把已分类、已讲解的概念学习写入 LearningActivity 和 AdHocIntent；必须先完成 learn_concept 分类。",
    is_side_effect=True,
)
def execute(
    db: Session,
    *,
    caller_user_id: int,
    arguments: dict,
    tool_context: ToolContext,
    emit_card_patch=None,
) -> dict:
    if settings.agent_force_action_error == "tool:write_learning_activity.fail":
        raise RuntimeError("forced write_learning_activity failure")

    args = WriteLearningActivityArgs.model_validate(arguments)
    if tool_context.last_intent_type != "learn_concept" or tool_context.last_intent_confidence is None:
        raise ToolError("classify_required", "写入学习活动前必须先完成 learn_concept 意图分类")
    if float(tool_context.last_intent_confidence) < float(settings.ad_hoc_intent_confidence_threshold):
        raise ToolError("low_confidence_intent", "意图分类置信度不足，不能写入学习活动")

    allowed = valid_point_ids()
    safe_point_ids = [point_id for point_id in args.point_ids if point_id in allowed]
    if not safe_point_ids:
        raise ToolError("no_valid_point_ids", "传入的 point_ids 全部不在 408 大纲内")

    alignment = compute_alignment(db, user_id=caller_user_id, point_ids=safe_point_ids)
    with db.begin_nested():
        intent = AdHocIntent(
            user_id=caller_user_id,
            thread_id=UUID(str(tool_context.thread_id)),
            source_message_id=UUID(str(tool_context.user_message_id)) if tool_context.user_message_id else None,
            raw_text=tool_context.raw_user_text[:500],
            classified_type="learn_concept",
            classified_confidence=float(tool_context.last_intent_confidence),
            point_ids_detected=safe_point_ids,
            alignment=alignment,
            out_of_scope=False,
        )
        db.add(intent)
        db.flush()

        ref_id = str(args.concept_explanation_id) if args.concept_explanation_id else safe_point_ids[0]
        activity = LearningActivity(
            user_id=caller_user_id,
            type="concept_explained",
            ref_type="concept_explanation",
            ref_id=ref_id,
            duration_ms=int(args.duration_ms or 0),
            alignment=alignment,
            ad_hoc_intent_id=intent.id,
            occurred_at=_now(),
        )
        db.add(activity)
        db.flush()

    tool_context.note_side_effect(f"learning_activity_written:{activity.id}")
    tool_context.note_side_effect(f"ad_hoc_intent_written:{intent.id}")
    if emit_card_patch is not None and tool_context.last_concept_card_id:
        try:
            patched = emit_card_patch(
                tool_context.last_concept_card_id,
                {"payload": {"alignment": alignment, "in_today_plan": alignment == "aligned"}},
            )
        except Exception:
            patched = False
        if patched:
            tool_context.note_side_effect(f"concept_card_patched:{tool_context.last_concept_card_id}")
        else:
            tool_context.note_side_effect(f"concept_card_patch_failed:{tool_context.last_concept_card_id}")
    return {
        "learning_activity_id": str(activity.id),
        "ad_hoc_intent_id": str(intent.id),
        "alignment": alignment,
        "point_ids_persisted": safe_point_ids,
    }
