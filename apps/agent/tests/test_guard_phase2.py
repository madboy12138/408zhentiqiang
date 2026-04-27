from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest

from app.orchestrator.nodes.guard import (
    GuardRejected,
    validate_action,
    validate_card_part,
    validate_card_payload,
    validate_state_transition,
    validate_system_fields,
)


def _question_payload() -> dict:
    return {
        "context": "practice",
        "mode": "practice",
        "session_id": str(uuid4()),
        "plan_task_id": str(uuid4()),
        "sequence_number": 1,
        "total_questions": 3,
        "question_uid": "q_demo_1",
        "exam_code": "408",
        "section": "DS",
        "title": "单链表插入",
        "stem": "插入前通常需要定位什么？",
        "options": [{"key": "A", "text": "前驱结点"}],
        "point_ids": ["408-DS-2-1"],
    }


VALID_BASE_PAYLOADS: dict[str, dict] = {
    "plan_card": {
        "scope": "goal",
        "plan_id": str(uuid4()),
        "valid_from": "2026-04-24",
        "valid_to": "2026-05-08",
        "confidence_level": "high",
        "rationale": "按诊断结果先补数据结构。",
        "tasks": [{"id": str(uuid4()), "title": "链表练习"}],
    },
    "question_card": _question_payload(),
    "practice_question": _question_payload(),
    "review_question": {**_question_payload(), "context": "review", "wrong_book_item_id": 1},
    "session_summary": {
        "mode": "practice_summary",
        "session_id": str(uuid4()),
        "correct": 2,
        "total": 3,
        "accuracy": 2 / 3,
        "time_spent_ms": 120000,
    },
    "practice_summary": {
        "mode": "practice_summary",
        "session_id": str(uuid4()),
        "correct": 2,
        "total": 3,
        "accuracy": 2 / 3,
    },
    "review_summary": {
        "mode": "review_summary",
        "session_id": str(uuid4()),
        "correct": 3,
        "total": 3,
        "accuracy": 1,
    },
    "concept_explanation_card": {
        "concept_explanation_id": str(uuid4()),
        "point_id": "408-OS-2-4",
        "point_name": "页面置换",
        "subject": "OS",
        "chapter": "虚拟内存",
        "explanation_md": "LRU 根据最近使用情况淘汰页面。",
    },
    "wrong_book_card": {
        "due_today_count": 3,
        "total_open_count": 12,
        "recent_added_count": 2,
    },
    "plan_adjustment_card": {
        "pending_count": 1,
        "candidates": [
            {
                "candidate_id": str(uuid4()),
                "kind": "review_task",
                "source": "plan_policy_low_practice_score",
                "title": "复习：线性表练习",
                "target_date": "2026-04-25",
                "point_ids": ["408-DS-P1"],
                "question_uids": ["q-1"],
                "next_suggestion": "建议复盘本次错题。",
            }
        ],
        "updated_at": "2026-04-24T10:00:00+00:00",
    },
    "daily_retrospective": {
        "retrospective_id": str(uuid4()),
        "local_date": "2026-04-24",
        "status": "active",
        "segments": {"header": {"total_minutes": 90}, "evidence": {}},
        "agent_summary": {"affirmation": "今天完成了复习。"},
    },
    "self_assessment": {
        "subjects": ["DS", "CO", "OS", "CN"],
        "entries": {"DS": {"level": "basic"}},
    },
    "diagnostic_test": {
        "phase": "basic",
        "diagnostic_test_id": str(uuid4()),
        "questions": [{"question_uid": "q_demo_1", "sequence_number": 1}],
        "answers": {},
    },
}


def _valid_samples(payload: dict) -> list[dict]:
    base = deepcopy(payload)
    with_system_fields = deepcopy(payload)
    with_system_fields["system_fields"] = []
    with_extra = deepcopy(payload)
    with_extra["guard_extra"] = {"accepted": True}
    with_origin_hint = deepcopy(payload)
    with_origin_hint["origin_hint"] = "unit-test"
    with_version = deepcopy(payload)
    with_version["version"] = 1
    return [base, with_system_fields, with_extra, with_origin_hint, with_version]


def _invalid_samples(card_type: str, payload: dict) -> list[dict]:
    required_key = next(iter(payload.keys()))
    missing_required = deepcopy(payload)
    missing_required.pop(required_key, None)

    wrong_required_type = deepcopy(payload)
    wrong_required_type[required_key] = None

    not_object = []

    empty = {}

    domain_invalid = deepcopy(payload)
    if card_type in {"session_summary", "practice_summary", "review_summary"}:
        domain_invalid["accuracy"] = 1.5
    elif card_type in {"question_card", "practice_question", "review_question"}:
        domain_invalid["sequence_number"] = 0
    elif card_type == "wrong_book_card":
        domain_invalid["due_today_count"] = -1
    elif card_type == "concept_explanation_card":
        domain_invalid["subject"] = "MATH"
    elif card_type == "diagnostic_test":
        domain_invalid["questions"] = []
    else:
        domain_invalid[required_key] = 123 if isinstance(payload[required_key], str) else ""

    return [missing_required, wrong_required_type, not_object, empty, domain_invalid]


@pytest.mark.parametrize("card_type", sorted(VALID_BASE_PAYLOADS))
def test_guard_accepts_five_valid_payload_samples_per_card_type(card_type: str) -> None:
    samples = _valid_samples(VALID_BASE_PAYLOADS[card_type])

    assert len(samples) == 5
    for sample in samples:
        validate_card_payload(card_type, sample)


@pytest.mark.parametrize("card_type", sorted(VALID_BASE_PAYLOADS))
def test_guard_rejects_five_invalid_payload_samples_per_card_type(card_type: str) -> None:
    samples = _invalid_samples(card_type, VALID_BASE_PAYLOADS[card_type])

    assert len(samples) == 5
    for sample in samples:
        with pytest.raises(GuardRejected):
            validate_card_payload(card_type, sample)  # type: ignore[arg-type]


def test_guard_rejects_unknown_action() -> None:
    with pytest.raises(GuardRejected):
        validate_action("plan_card", "delete_everything")


def test_guard_rejects_illegal_state_transition() -> None:
    with pytest.raises(GuardRejected):
        validate_state_transition("submitted", "active")


def test_guard_rejects_llm_system_field_overwrite() -> None:
    with pytest.raises(GuardRejected):
        validate_system_fields(
            {
                "system_fields": ["segments.header.total_minutes"],
                "segments": {"header": {"total_minutes": 90}},
            },
            source="llm",
        )


def test_guard_deny_list_enforced_without_llm_declaration() -> None:
    from app.orchestrator.nodes.guard import validate_card_payload

    llm_payload = {
        "question_uid": "fake-uid-from-llm",
        "sequence_number": 1,
        "total_questions": 1,
        "options": [{"key": "A", "text": "伪造题目"}],
        "context": "practice",
        "mode": "practice",
    }
    with pytest.raises(GuardRejected) as exc_info:
        validate_card_payload("question_card", llm_payload, source="llm")
    assert exc_info.value.code == "system_field_overwrite"


def test_guard_deny_list_allows_system_source() -> None:
    from app.orchestrator.nodes.guard import validate_card_payload

    system_payload = dict(VALID_BASE_PAYLOADS["question_card"])
    validate_card_payload("question_card", system_payload, source="system")


def test_guard_deny_list_covers_retrospective_summary() -> None:
    with pytest.raises(GuardRejected) as exc_info:
        validate_system_fields(
            {
                "segments": {"header": {"total_minutes": 90}},
            },
            source="llm",
            card_type="daily_retrospective",
        )
    assert exc_info.value.code == "system_field_overwrite"


def test_guard_accepts_complete_card_part() -> None:
    card = {
        "type": "card",
        "card_id": str(uuid4()),
        "card_type": "wrong_book_card",
        "card_version": "1.0",
        "state": "active",
        "payload": VALID_BASE_PAYLOADS["wrong_book_card"],
        "actions": [{"action_id": "start_review", "label": "开始复习", "kind": "primary", "handler": "server"}],
    }

    validate_card_part(card)
