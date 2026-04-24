from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from app.generators.self_assessment import (
    CompletedSelfAssessmentInput,
    SelfAssessmentGenerator,
    SelfAssessmentInput,
)
from app.orchestrator.nodes.guard import GuardRejected, validate_card_part, validate_card_patch


GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "self_assessment_generator_cases.json"


def _load_cases() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _action_ids(card_or_patch: dict) -> list[str]:
    return [str(action.get("action_id")) for action in card_or_patch.get("actions") or []]


def _assert_expected(result: dict, expected: dict) -> bool:
    payload = result["payload"]
    entries = payload.get("entries") or {}
    if payload.get("system_fields") is not None:
        return False
    if "state" in expected and result["state"] != expected["state"]:
        return False
    if "subjects" in expected and payload.get("subjects") != expected["subjects"]:
        return False
    if "entry_count" in expected and len(entries) != expected["entry_count"]:
        return False
    if "entry_keys" in expected and list(entries.keys()) != expected["entry_keys"]:
        return False
    if "action_ids" in expected and _action_ids(result) != expected["action_ids"]:
        return False
    if "self_assessment_id" in expected and payload.get("self_assessment_id") != expected["self_assessment_id"]:
        return False
    if "submitted_at" in expected and payload.get("submitted_at") != expected["submitted_at"]:
        return False
    section_expectations = {
        "ds_level": ("DS", "level"),
        "ds_notes": ("DS", "notes"),
        "os_level": ("OS", "level"),
        "cn_level": ("CN", "level"),
    }
    for key, (section, field) in section_expectations.items():
        if key in expected and (entries.get(section) or {}).get(field) != expected[key]:
            return False
    return True


def _run_case(case: dict) -> bool:
    generator = SelfAssessmentGenerator()
    kind = case["kind"]
    try:
        if kind == "invalid":
            SelfAssessmentInput.model_validate(case["input"])
            return False
        if kind == "invalid_completed_patch":
            CompletedSelfAssessmentInput.model_validate(case["input"])
            return False
        if kind == "completed_patch":
            base = generator.generate_card(SelfAssessmentInput(rows=[]))
            patch = generator.generate_completed_patch(CompletedSelfAssessmentInput.model_validate(case["input"]), current_card=base)
            result = validate_card_patch(base, patch)
        else:
            result = generator.generate_card(SelfAssessmentInput.model_validate(case["input"]))
            validate_card_part(result)
    except (GuardRejected, ValidationError):
        return bool(case["expect"].get("rejected"))
    return _assert_expected(result, case["expect"])


def test_self_assessment_generator_golden_eval_pass_rate() -> None:
    cases = _load_cases()
    assert 10 <= len(cases) <= 15

    passed = sum(1 for case in cases if _run_case(case))
    pass_rate = passed / len(cases)

    assert pass_rate >= 0.85
