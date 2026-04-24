from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from app.generators.explanation import ExplanationGenerator, ExplanationInput
from app.orchestrator.nodes.guard import GuardRejected, validate_card_part, validate_card_payload


GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "explanation_generator_cases.json"


def _load_cases() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _assert_expected(card: dict, expected: dict) -> bool:
    payload = card["payload"]
    origin = card.get("origin") or {}
    refs = origin.get("refs") or []
    if payload.get("system_fields") is not None:
        return False
    for key in ("subject", "alignment", "in_today_plan", "is_shared", "generated_at"):
        if key in expected and payload.get(key) != expected[key]:
            return False
    if "origin_type" in expected and origin.get("type") != expected["origin_type"]:
        return False
    if "origin_label" in expected and origin.get("label") != expected["origin_label"]:
        return False
    if "origin_ref_count" in expected and len(refs) != expected["origin_ref_count"]:
        return False
    if "first_ref_id" in expected and (not refs or refs[0].get("id") != expected["first_ref_id"]):
        return False
    if "first_ref_navigable" in expected and (not refs or refs[0].get("navigable") is not expected["first_ref_navigable"]):
        return False
    if "related_question_count" in expected and len(payload.get("related_questions") or []) != expected["related_question_count"]:
        return False
    return True


def _run_case(case: dict) -> bool:
    generator = ExplanationGenerator()
    try:
        if case["kind"] == "invalid":
            ExplanationInput.model_validate(case["input"])
            return False
        card = generator.generate_card(ExplanationInput.model_validate(case["input"]))
        if case["kind"] == "llm_system_fields":
            payload = {**card["payload"], "system_fields": ["point_id"]}
            validate_card_payload("concept_explanation_card", payload, source="llm")
            return False
        validate_card_part(card)
    except (GuardRejected, ValidationError):
        return bool(case["expect"].get("rejected"))
    return _assert_expected(card, case["expect"])


def test_explanation_generator_golden_eval_pass_rate() -> None:
    cases = _load_cases()
    assert 10 <= len(cases) <= 15

    passed = sum(1 for case in cases if _run_case(case))
    pass_rate = passed / len(cases)

    assert pass_rate >= 0.85
