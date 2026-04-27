from __future__ import annotations

from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from app.generators import ExplanationInput
from app.orchestrator.nodes import persist as persist_module
from app.orchestrator.state import AgentState
from app.services.concept_service import fetch_or_generate_concept_explanation
from app.services.syllabus_service import point_by_id


class ConceptEnricherError(ValueError):
    pass


def _payload(state: AgentState) -> dict[str, Any]:
    value = state.get("generator_input") or {}
    if not isinstance(value, dict):
        raise ConceptEnricherError("generator_input must be an object")
    return dict(value)


def _already_enriched(data: dict[str, Any]) -> dict[str, Any] | None:
    try:
        enriched = ExplanationInput.model_validate(data)
    except ValidationError:
        return None
    return enriched.model_dump(mode="json", exclude_none=True)


def _current_plan_point_ids(state: AgentState) -> set[str]:
    user_context = state.get("user_context") or {}
    if not isinstance(user_context, dict):
        return set()
    current_plan = user_context.get("current_plan") or {}
    if not isinstance(current_plan, dict):
        return set()
    raw_point_ids = current_plan.get("point_ids") or []
    if not isinstance(raw_point_ids, list):
        return set()
    return {str(point_id).strip() for point_id in raw_point_ids if str(point_id or "").strip()}


def concept_enricher_node(state: AgentState) -> dict[str, Any]:
    data = _payload(state)
    existing = _already_enriched(data)
    if existing is not None:
        return {"generator_input": existing}

    point_id = str(data.get("point_id") or "").strip()
    if not point_id:
        raise ConceptEnricherError("concept_explanation_card generator_input requires point_id")
    point = point_by_id(point_id)
    if point is None:
        raise ConceptEnricherError(f"unknown point_id: {point_id}")

    with persist_module.SessionLocal() as db:
        try:
            explanation, _cached = fetch_or_generate_concept_explanation(db, point=point)
            db.commit()
        except Exception:
            db.rollback()
            raise

    in_today_plan = point_id in _current_plan_point_ids(state)
    explanation_id = getattr(explanation, "id", None) or uuid4().hex
    generated_at = getattr(explanation, "generated_at", None)
    if generated_at is not None:
        generated_at = generated_at.isoformat()

    enriched = ExplanationInput(
        concept_explanation_id=str(explanation_id),
        point_id=str(explanation.point_id),
        point_name=str(explanation.point_name),
        subject=explanation.subject,
        chapter=explanation.chapter,
        in_today_plan=in_today_plan,
        alignment="aligned" if in_today_plan else "tangent",
        explanation_md=str(explanation.explanation_md),
        generated_at=generated_at,
        is_shared=bool(explanation.is_shared),
        related_questions=[],
        trigger="direct_request",
    )
    return {"generator_input": enriched.model_dump(mode="json", exclude_none=True)}
