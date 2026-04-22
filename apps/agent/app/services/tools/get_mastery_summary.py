from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import UserKnowledgeState
from app.services.tools.registry import register_tool


class GetMasterySummaryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=3, ge=1, le=10)


def _score(value) -> float:
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


@register_tool(
    name="get_mastery_summary",
    schema=GetMasterySummaryArgs,
    description="Get the user's weakest knowledge points by mastery score",
)
def execute(db: Session, *, caller_user_id: int, arguments: dict) -> dict:
    limit = int(arguments.get("limit") or 3)
    rows = db.scalars(
        select(UserKnowledgeState)
        .where(UserKnowledgeState.user_id == caller_user_id)
        .order_by(UserKnowledgeState.mastery_score.asc(), UserKnowledgeState.updated_at.desc())
        .limit(limit)
    ).all()
    weakest = [
        {
            "point_id": row.point_id,
            "mastery_score": _score(row.mastery_score),
            "confidence": _score(row.confidence),
            "last_activity_at": row.last_activity_at.isoformat() if row.last_activity_at else None,
        }
        for row in rows
    ]
    return {
        "limit": limit,
        "weakest": weakest,
        "note": "" if weakest else "暂无掌握度记录",
    }
