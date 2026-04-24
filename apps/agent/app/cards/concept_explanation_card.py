from __future__ import annotations

from app.models import ConceptExplanation


CONCEPT_EXPLANATION_CARD_TYPE = "concept_explanation_card"
CONCEPT_EXPLANATION_CARD_VERSION = "1.0"


def build_concept_explanation_card(
    *,
    explanation: ConceptExplanation,
    alignment: str,
    in_today_plan: bool,
    origin: dict | None = None,
) -> dict:
    from app.generators.explanation import ExplanationGenerator, ExplanationInput

    return ExplanationGenerator().generate_card(
        ExplanationInput(
            concept_explanation_id=str(explanation.id),
            point_id=explanation.point_id,
            point_name=explanation.point_name,
            subject=explanation.subject,
            chapter=explanation.chapter,
            in_today_plan=bool(in_today_plan),
            alignment=alignment,
            explanation_md=explanation.explanation_md,
            generated_at=explanation.generated_at.isoformat() if explanation.generated_at else None,
            is_shared=bool(explanation.is_shared),
            related_questions=[],
            origin=origin,
        )
    )
