from __future__ import annotations

from uuid import NAMESPACE_URL, uuid5

from app.models import ConceptExplanation


CONCEPT_EXPLANATION_CARD_TYPE = "concept_explanation_card"
CONCEPT_EXPLANATION_CARD_VERSION = "1.0"


def build_concept_explanation_card(
    *,
    explanation: ConceptExplanation,
    alignment: str,
    in_today_plan: bool,
) -> dict:
    card_id = uuid5(NAMESPACE_URL, f"kaoyan-agent/concept-explanation-card/{explanation.id}")
    return {
        "type": "card",
        "card_id": str(card_id),
        "card_type": CONCEPT_EXPLANATION_CARD_TYPE,
        "card_version": CONCEPT_EXPLANATION_CARD_VERSION,
        "state": "active",
        "payload": {
            "concept_explanation_id": str(explanation.id),
            "point_id": explanation.point_id,
            "point_name": explanation.point_name,
            "subject": explanation.subject,
            "chapter": explanation.chapter,
            "in_today_plan": bool(in_today_plan),
            "alignment": alignment,
            "explanation_md": explanation.explanation_md,
            "generated_at": explanation.generated_at.isoformat() if explanation.generated_at else None,
            "is_shared": bool(explanation.is_shared),
            "related_questions": [],
        },
        "actions": [
            {"action_id": "mark_helpful", "label": "有帮助", "kind": "secondary", "handler": "client"},
            {
                "action_id": "practice_with_concept",
                "label": "刷 3 题巩固",
                "kind": "primary",
                "handler": "server",
                "disabled": True,
                "disabled_reason": "Slice 10 上线后启用",
            },
        ],
        "meta": {"source": "system", "journey": "journey_12_ad_hoc_learning"},
    }
