from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from app.generators.retrospective import RetrospectiveGenerator, RetrospectiveInput
from app.orchestrator.nodes.guard import GuardRejected, validate_card_part, validate_card_patch


GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "retrospective_generator_cases.json"


def _load_cases() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _base_card(state: str = "active") -> dict:
    return RetrospectiveGenerator().generate_card(
        RetrospectiveInput(
            retrospective_id="00000000-0000-4000-8000-000000000001",
            local_date="2026-04-23",
            status=state,
            total_minutes=45,
            activity_count=2,
            evidence={"practice": {"total": 5}},
        )
    )


def _action_ids(card_or_patch: dict) -> list[str]:
    return [str(action.get("action_id")) for action in card_or_patch.get("actions") or []]


def _assert_expected(card: dict, expected: dict) -> bool:
    payload = card["payload"]
    segments = payload.get("segments") or {}
    header = segments.get("header") or {}
    next_plan_summary = payload.get("next_plan_summary") or {}
    if payload.get("system_fields") is not None:
        return False
    if "state" in expected and card["state"] != expected["state"]:
        return False
    if "status" in expected and payload.get("status") != expected["status"]:
        return False
    if "total_minutes" in expected and header.get("total_minutes") != expected["total_minutes"]:
        return False
    if "activity_count" in expected and header.get("activity_count") != expected["activity_count"]:
        return False
    if "action_ids" in expected and _action_ids(card) != expected["action_ids"]:
        return False
    if "agent_summary" in expected and payload.get("agent_summary") != expected["agent_summary"]:
        return False
    if "agent_suggestion" in expected and (payload.get("agent_summary") or {}).get("suggestion") != expected["agent_suggestion"]:
        return False
    if "suggestion_count" in expected and len(payload.get("next_day_suggestions") or []) != expected["suggestion_count"]:
        return False
    if "summary_error" in expected and payload.get("summary_error") != expected["summary_error"]:
        return False
    if "user_reflection_text" in expected and payload.get("user_reflection_text") != expected["user_reflection_text"]:
        return False
    if "tasks_added" in expected and next_plan_summary.get("tasks_added") != expected["tasks_added"]:
        return False
    if "rolled_from_yesterday" in expected and next_plan_summary.get("rolled_from_yesterday") != expected["rolled_from_yesterday"]:
        return False
    return True


def _run_case(case: dict) -> bool:
    generator = RetrospectiveGenerator()
    try:
        if case["kind"] == "invalid":
            RetrospectiveInput.model_validate(case["input"])
            return False
        if case["kind"] == "summary_patch":
            base = _base_card("pending")
            patch = generator.generate_summary_patch(**case["input"], current_card=base)
            card = validate_card_patch(base, patch)
        elif case["kind"] == "reflection_patch":
            base = _base_card("active")
            patch = generator.generate_reflection_patch(case["input"]["text"], current_card=base)
            card = validate_card_patch(base, patch)
        elif case["kind"] == "completed_patch":
            base = _base_card("active")
            patch = generator.generate_completed_patch(current_card=base)
            card = validate_card_patch(base, patch)
        elif case["kind"] == "next_plan_patch":
            base = _base_card("active")
            patch = generator.generate_next_plan_completed_patch(**case["input"], current_card=base)
            card = validate_card_patch(base, patch)
        else:
            card = generator.generate_card(
                RetrospectiveInput.model_validate(case["input"]),
                summary_error=case.get("summary_error"),
            )
            if case["kind"] == "llm_system_fields":
                payload = {
                    **card["payload"],
                    "system_fields": ["segments.header.total_minutes"],
                }
                generator.reject_llm_system_field_payload(payload)
                return False
            validate_card_part(card)
    except (GuardRejected, ValidationError):
        return bool(case["expect"].get("rejected"))
    return _assert_expected(card, case["expect"])


def test_retrospective_generator_golden_eval_pass_rate() -> None:
    cases = _load_cases()
    assert 10 <= len(cases) <= 15

    passed = sum(1 for case in cases if _run_case(case))
    pass_rate = passed / len(cases)

    assert pass_rate >= 0.85
