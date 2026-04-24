from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from app.generators.question import (
    DiagnosticCardInput,
    QuestionGenerator,
    QuestionInput,
    QuestionSubmitPatchInput,
)
from app.orchestrator.nodes.guard import GuardRejected, validate_card_part, validate_card_patch


GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "question_generator_cases.json"


def _load_cases() -> list[dict]:
    return json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))


def _base_question(kind: str) -> dict:
    payload = {
        "context": "review" if kind == "review" else "practice",
        "mode": "practice",
        "session_id": f"{kind}-session-base",
        "sequence_number": 1,
        "total_questions": 2,
        "question_uid": f"q-{kind}-base",
        "exam_code": "408",
        "section": "DS",
        "stem": "题干",
        "options": [{"key": "A", "text": "A"}],
        "journey": "journey_6_wrong_review" if kind == "review" else "journey_5_practice",
    }
    if kind == "review":
        payload["wrong_book_item_id"] = 1
        payload["include_review_placeholders"] = True
    return QuestionGenerator().generate_question_card(QuestionInput.model_validate(payload))


def _action_ids(card_or_patch: dict) -> list[str]:
    return [str(action.get("action_id")) for action in card_or_patch.get("actions") or []]


def _assert_question(card: dict, expected: dict) -> bool:
    payload = card["payload"]
    if payload.get("system_fields") is not None:
        return False
    for key in ("card_type", "state"):
        if key in expected and card.get(key) != expected[key]:
            return False
    for key in (
        "context",
        "mode",
        "section",
        "sequence_number",
        "plan_task_id",
        "wrong_book_item_id",
        "submitted",
        "selected",
        "correct",
        "answer",
        "time_spent_ms",
        "mastered",
    ):
        if key in expected and payload.get(key) != expected[key]:
            return False
    if expected.get("has_plan_task_key") and "plan_task_id" not in payload:
        return False
    if "action_ids" in expected and _action_ids(card) != expected["action_ids"]:
        return False
    return True


def _assert_diagnostic(card: dict, expected: dict) -> bool:
    payload = card["payload"]
    if card.get("card_type") != expected.get("card_type"):
        return False
    if card.get("state") != expected.get("state"):
        return False
    if "phase" in expected and payload.get("phase") != expected["phase"]:
        return False
    if "question_count" in expected and len(payload.get("questions") or []) != expected["question_count"]:
        return False
    if "answer_count" in expected and len(payload.get("answers") or {}) != expected["answer_count"]:
        return False
    if "score" in expected and (payload.get("stats") or {}).get("score") != expected["score"]:
        return False
    if "action_ids" in expected and _action_ids(card) != expected["action_ids"]:
        return False
    return True


def _run_case(case: dict) -> bool:
    generator = QuestionGenerator()
    try:
        if case["kind"] == "invalid_question":
            QuestionInput.model_validate(case["input"])
            return False
        if case["kind"] == "invalid_diagnostic":
            DiagnosticCardInput.model_validate(case["input"])
            return False
        if case["kind"] == "question_card":
            card = generator.generate_question_card(QuestionInput.model_validate(case["input"]))
            validate_card_part(card)
            return _assert_question(card, case["expect"])
        if case["kind"] == "submit_patch":
            base = _base_question(case["base"])
            patch = generator.generate_submit_patch(QuestionSubmitPatchInput.model_validate(case["input"]), current_card=base)
            card = validate_card_patch(base, patch)
            return _assert_question(card, case["expect"])
        if case["kind"] == "diagnostic_card":
            card = generator.generate_diagnostic_card(DiagnosticCardInput.model_validate(case["input"]))
            validate_card_part(card)
            return _assert_diagnostic(card, case["expect"])
        base = generator.generate_diagnostic_card(
            DiagnosticCardInput.model_validate(
                {
                    "diagnostic_test_id": case["input"]["diagnostic_test_id"],
                    "questions": case["input"]["questions"],
                }
            )
        )
        patch = generator.generate_diagnostic_completed_patch(
            DiagnosticCardInput.model_validate(case["input"]),
            current_card=base,
        )
        card = validate_card_patch(base, patch)
        return _assert_diagnostic(card, case["expect"])
    except (GuardRejected, ValidationError):
        return bool(case["expect"].get("rejected"))


def test_question_generator_golden_eval_pass_rate() -> None:
    cases = _load_cases()
    assert 10 <= len(cases) <= 15

    passed = sum(1 for case in cases if _run_case(case))
    pass_rate = passed / len(cases)

    assert pass_rate >= 0.85
