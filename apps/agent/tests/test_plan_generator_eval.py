from __future__ import annotations

import json
from pathlib import Path

from app.generators.plan import PendingPlanInput, PlanCardInput, PlanGenerationResultPatchInput, PlanGenerator
from app.orchestrator.nodes.guard import validate_card_part, validate_card_patch


GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "plan_generator_cases.json"


def _load_cases() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _base_card(generator: PlanGenerator, state: str) -> dict:
    if state == "pending":
        return generator.generate_pending_card(
            PendingPlanInput(
                generation_id="00000000-0000-4000-8000-000000000001",
                diagnostic_test_id="00000000-0000-4000-8000-000000000002",
            )
        )
    return generator.generate_plan_card(
        PlanCardInput(
            plan_id="00000000-0000-4000-8000-000000000003",
            valid_from="2026-04-24",
            valid_to="2026-05-07",
            state=state,
            rationale="已有计划。",
            tasks=[],
        )
    )


def _action_ids(card_or_patch: dict) -> list[str]:
    return [str(action.get("action_id")) for action in card_or_patch.get("actions") or []]


def _assert_expected(result: dict, expected: dict) -> bool:
    payload = result.get("payload") or {}
    if payload.get("system_fields") is not None:
        return False
    if "state" in expected and result.get("state") != expected["state"]:
        return False
    if "mode" in expected and payload.get("mode") != expected["mode"]:
        return False
    if "scope" in expected and payload.get("scope") != expected["scope"]:
        return False
    if "confidence_level" in expected and payload.get("confidence_level") != expected["confidence_level"]:
        return False
    if "diagnostic_test_id" in expected and payload.get("diagnostic_test_id") != expected["diagnostic_test_id"]:
        return False
    if "plan_id" in expected and payload.get("plan_id") != expected["plan_id"]:
        return False
    if "valid_from" in expected and payload.get("valid_from") != expected["valid_from"]:
        return False
    if "valid_to" in expected and payload.get("valid_to") != expected["valid_to"]:
        return False
    if "rationale" in expected and payload.get("rationale") != expected["rationale"]:
        return False
    if "action_ids" in expected and _action_ids(result) != expected["action_ids"]:
        return False
    if "task_count" in expected and len(payload.get("tasks") or []) != expected["task_count"]:
        return False
    if expected.get("is_first_plan") and not (result.get("meta") or {}).get("is_first_plan"):
        return False
    if expected.get("keeps_null_narrative"):
        tasks = payload.get("tasks") or []
        if not tasks or "narrative" not in tasks[0] or tasks[0]["narrative"] is not None:
            return False
    if "first_task_completed" in expected:
        tasks = payload.get("tasks") or []
        if not tasks or tasks[0].get("completed") is not expected["first_task_completed"]:
            return False
    if "first_task_section" in expected:
        tasks = payload.get("tasks") or []
        if not tasks or tasks[0].get("section") != expected["first_task_section"]:
            return False
    if "second_task_title" in expected:
        tasks = payload.get("tasks") or []
        if len(tasks) < 2 or tasks[1].get("title") != expected["second_task_title"]:
            return False
    if expected.get("error_is_null") and payload.get("error") is not None:
        return False
    if "error_code" in expected and (payload.get("error") or {}).get("code") != expected["error_code"]:
        return False
    return True


def _run_case(case: dict) -> bool:
    generator = PlanGenerator()
    kind = case["kind"]
    if kind == "pending_card":
        result = generator.generate_pending_card(PendingPlanInput.model_validate(case["input"]))
        validate_card_part(result)
    elif kind == "plan_card":
        result = generator.generate_plan_card(PlanCardInput.model_validate(case["input"]))
        validate_card_part(result)
    elif kind == "result_patch":
        base = _base_card(generator, case["base_state"])
        patch = generator.generate_result_patch(PlanGenerationResultPatchInput.model_validate(case["input"]))
        result = validate_card_patch(base, patch)
    else:
        base = _base_card(generator, case["base_state"])
        patch = generator.generate_pending_patch(PendingPlanInput.model_validate(case["input"]), clear_plan_fields=True)
        result = validate_card_patch(base, patch)
    return _assert_expected(result, case["expect"])


def test_plan_generator_golden_eval_pass_rate() -> None:
    cases = _load_cases()
    assert 10 <= len(cases) <= 15

    passed = sum(1 for case in cases if _run_case(case))
    pass_rate = passed / len(cases)

    assert pass_rate >= 0.85
