from __future__ import annotations

from typing import Callable

from app.services.scoring_scorers import (
    score_with_essay_rubric,
    score_with_rule_based_blank,
    score_with_subjective_rubric,
)


SCORER_REGISTRY: dict[str, Callable] = {
    "subjective_rubric": score_with_subjective_rubric,
    "essay": score_with_essay_rubric,
    "rule_based_blank": score_with_rule_based_blank,
}


def get_scorer(scorer_key: str):
    return SCORER_REGISTRY.get(str(scorer_key or "").strip())
