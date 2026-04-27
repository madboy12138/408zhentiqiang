from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import select

from app.services.plan.candidates import (
    REVIEW_TASK_CANDIDATE_SOURCE,
    serialize_plan_candidate,
    upsert_review_task_candidate,
)

PlanPolicyDecisionType = Literal[
    "mark_task_done",
    "emit_dialog_hook",
    "patch_plan_card",
    "suggest_review_task",
    "update_learning_focus",
    "no_op",
]

AUTO_DONE_MODULE_NAME = "_kaoyan_agent_plan_auto_done"
SUPPORTED_AUTO_DONE_ACTIVITY_TYPES = {
    "practice_session",
    "review_session",
    "mock_exam_session",
    "diagnostic",
}
PLAN_TASK_ACTIVITY_TYPES = {
    "practice_session",
    "review_session",
    "mock_exam_session",
}
LOW_PRACTICE_SCORE_THRESHOLD = 0.5
LOW_PRACTICE_POINT_LIMIT = 5
SUGGESTED_REVIEW_ESTIMATED_MINUTES = 20
DEFAULT_NEXT_SUGGESTION = "返回首页查看下一项计划任务。"


@dataclass(frozen=True)
class PlanPolicyDecision:
    type: PlanPolicyDecisionType
    reason: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanPolicyResult:
    decisions: list[PlanPolicyDecision]
    completed: bool = False
    plan_task_id: str | None = None
    plan_card_patch: dict | None = None
    dialog_hook_context: dict | None = None
    effects: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanPolicyExecution:
    follow_up_messages: list[list[dict]]
    follow_up_card_type_patches: list[tuple[str, dict]]
    summary_payload_patch: dict[str, Any]
    executed_decisions: list[dict[str, Any]]


def _value(activity: Any, key: str) -> Any:
    if isinstance(activity, dict):
        return activity.get(key)
    return getattr(activity, key, None)


def _activity_type(activity: Any) -> str:
    return str(_value(activity, "type") or "").strip()


def _ref_type(activity: Any) -> str:
    return str(_value(activity, "ref_type") or "").strip()


def _load_auto_done_module():
    existing = sys.modules.get(AUTO_DONE_MODULE_NAME)
    if existing is not None:
        return existing

    module_path = Path(__file__).resolve().parent / "auto_done.py"
    spec = importlib.util.spec_from_file_location(AUTO_DONE_MODULE_NAME, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load plan auto_done hook from {module_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[AUTO_DONE_MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


def _should_run_auto_done(activity: Any) -> bool:
    activity_type = _activity_type(activity)
    if activity_type not in SUPPORTED_AUTO_DONE_ACTIVITY_TYPES:
        return False
    if activity_type in PLAN_TASK_ACTIVITY_TYPES and _ref_type(activity) != "plan_task":
        return False
    return True


def _check_and_complete(db, *, user_id: int, activity: Any) -> dict[str, Any]:
    if not _should_run_auto_done(activity):
        return {
            "completed": False,
            "reason": "non_plan_activity",
        }
    return _load_auto_done_module().check_and_complete(db, user_id=user_id, activity=activity)


def _build_plan_card_patch(db, *, user_id: int, plan_task_id: str | None, include_plan_card_patch: bool) -> dict | None:
    if not include_plan_card_patch or not plan_task_id:
        return None

    try:
        from app.services.plan.orchestrator import patch_plan_card_task_completed
    except Exception:
        return None
    return patch_plan_card_task_completed(db, user_id=user_id, plan_task_id=plan_task_id) or None


def _practice_accuracy(context: dict[str, Any]) -> float | None:
    practice_result = context.get("practice_result") if isinstance(context.get("practice_result"), dict) else None
    if practice_result is None:
        return None
    if practice_result.get("accuracy") is not None:
        try:
            return float(practice_result["accuracy"])
        except (TypeError, ValueError):
            return None
    try:
        total = int(practice_result.get("total") or 0)
        correct = int(practice_result.get("correct") or 0)
    except (TypeError, ValueError):
        return None
    if total <= 0:
        return None
    return correct / total


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _dedupe(values: list[str], *, limit: int | None = None) -> list[str]:
    deduped = list(dict.fromkeys(value for value in values if value))
    return deduped[:limit] if limit is not None else deduped


def _wrong_question_point_ids(db, *, wrong_question_uids: list[str]) -> list[str]:
    uids = _dedupe(wrong_question_uids)
    if not uids:
        return []
    from app.models import Question

    rows = db.scalars(select(Question).where(Question.question_uid.in_(uids))).all()
    by_uid = {str(row.question_uid): _string_list(row.point_ids) for row in rows}
    point_ids: list[str] = []
    for uid in uids:
        point_ids.extend(by_uid.get(uid, []))
    return _dedupe(point_ids, limit=LOW_PRACTICE_POINT_LIMIT)


def _low_practice_next_suggestion(practice_result: dict[str, Any]) -> str:
    title = str(practice_result.get("plan_task_title") or "").strip()
    if title:
        return f"建议先复盘「{title}」里的错题，再安排一次同主题复习。"
    return "建议先复盘本次错题，再安排一次同主题复习。"


def _normalize_section(value: Any) -> str:
    normalized = str(value or "").strip().upper()
    section_map = {"NET": "CN"}
    normalized = section_map.get(normalized, normalized)
    return normalized if normalized in {"DS", "CO", "OS", "CN"} else "DS"


def _review_task_candidate(*, practice_result: dict[str, Any], point_ids: list[str], question_uids: list[str]) -> dict:
    plan_task_title = str(practice_result.get("plan_task_title") or "").strip()
    title = f"复习：{plan_task_title}" if plan_task_title else "复习本次错题"
    return {
        "source": REVIEW_TASK_CANDIDATE_SOURCE,
        "session_id": str(practice_result.get("session_id") or ""),
        "source_plan_task_id": practice_result.get("plan_task_id"),
        "section": _normalize_section(practice_result.get("section")),
        "question_uids": question_uids,
        "wrong_question_uids": question_uids,
        "point_ids": point_ids,
        "title": title,
        "estimated_minutes": SUGGESTED_REVIEW_ESTIMATED_MINUTES,
        "target_date_policy": "tomorrow",
        "accuracy": practice_result.get("accuracy"),
    }


def _low_practice_decisions(db, context: dict[str, Any]) -> list[PlanPolicyDecision]:
    accuracy = _practice_accuracy(context)
    if accuracy is None or accuracy >= LOW_PRACTICE_SCORE_THRESHOLD:
        return []
    practice_result = context.get("practice_result") if isinstance(context.get("practice_result"), dict) else {}
    wrong_question_uids = _string_list(practice_result.get("wrong_question_uids"))
    point_ids = _wrong_question_point_ids(db, wrong_question_uids=wrong_question_uids)
    enriched_practice_result = {
        **dict(practice_result),
        "accuracy": accuracy,
        "wrong_question_uids": wrong_question_uids,
        "point_ids": point_ids,
    }
    next_suggestion = _low_practice_next_suggestion(enriched_practice_result)
    candidate = _review_task_candidate(
        practice_result=enriched_practice_result,
        point_ids=point_ids,
        question_uids=wrong_question_uids,
    )
    suggestion_payload = {
        "source": REVIEW_TASK_CANDIDATE_SOURCE,
        "session_id": str(enriched_practice_result.get("session_id") or ""),
        "plan_task_id": enriched_practice_result.get("plan_task_id"),
        "plan_task_title": enriched_practice_result.get("plan_task_title"),
        "section": candidate["section"],
        "accuracy": accuracy,
        "correct": enriched_practice_result.get("correct"),
        "total": enriched_practice_result.get("total"),
        "wrong_question_uids": wrong_question_uids,
        "question_uids": wrong_question_uids,
        "point_ids": point_ids,
        "title": candidate["title"],
        "estimated_minutes": candidate["estimated_minutes"],
        "target_date_policy": candidate["target_date_policy"],
        "next_suggestion": next_suggestion,
        "review_task_candidate": candidate,
    }
    return [
        PlanPolicyDecision(
            type="emit_dialog_hook",
            reason="low_practice_score",
            payload={
                "scenario": "low_practice_score",
                "trigger": "learning_activity_created",
                "context": {"practice_result": enriched_practice_result},
            },
        ),
        PlanPolicyDecision(
            type="suggest_review_task",
            reason="low_practice_score",
            payload=suggestion_payload,
        ),
        PlanPolicyDecision(
            type="update_learning_focus",
            reason="low_practice_score",
            payload={
                "source": "low_practice_score",
                "session_id": suggestion_payload["session_id"],
                "plan_task_id": suggestion_payload["plan_task_id"],
                "point_ids": point_ids,
                "wrong_count": len(wrong_question_uids),
                "accuracy": accuracy,
            },
        ),
    ]


def evaluate_learning_activity(
    db,
    *,
    user_id: int,
    activity: Any,
    thread=None,
    context: dict[str, Any] | None = None,
    include_plan_card_patch: bool = True,
) -> PlanPolicyResult:
    """Evaluate a completed learning activity against plan policy.

    This function intentionally returns decisions only. Callers are responsible for
    emitting assistant messages, card patches, and stream events.
    """

    del thread
    policy_context = dict(context or {})
    decisions: list[PlanPolicyDecision] = []
    effects: dict[str, Any] = {}

    completion = _check_and_complete(db, user_id=user_id, activity=activity)
    completed = bool(completion.get("completed"))
    plan_task_id = str(completion.get("plan_task_id") or "").strip() or None
    if completed and plan_task_id:
        decisions.append(
            PlanPolicyDecision(
                type="mark_task_done",
                reason="learning_activity_completed_plan_task",
                payload={"plan_task_id": plan_task_id},
            )
        )
        plan_card_patch = _build_plan_card_patch(
            db,
            user_id=user_id,
            plan_task_id=plan_task_id,
            include_plan_card_patch=include_plan_card_patch,
        )
        if plan_card_patch:
            decisions.append(
                PlanPolicyDecision(
                    type="patch_plan_card",
                    reason="plan_task_status_changed",
                    payload=plan_card_patch,
                )
            )
            effects["plan_card_patch"] = True
    else:
        plan_card_patch = None
        decisions.append(
            PlanPolicyDecision(
                type="no_op",
                reason=str(completion.get("reason") or "plan_task_not_completed"),
                payload={"activity_type": _activity_type(activity)},
            )
        )

    low_practice_decisions = _low_practice_decisions(db, policy_context)
    dialog_hook_context = None
    if low_practice_decisions:
        decisions.extend(low_practice_decisions)
        low_practice = low_practice_decisions[0]
        dialog_hook_context = low_practice.payload.get("context") if isinstance(low_practice.payload, dict) else None
        for decision in low_practice_decisions:
            if decision.type == "suggest_review_task":
                effects["suggest_review_task"] = decision.payload
            elif decision.type == "update_learning_focus":
                effects["learning_focus"] = decision.payload

    return PlanPolicyResult(
        decisions=decisions,
        completed=completed,
        plan_task_id=plan_task_id,
        plan_card_patch=plan_card_patch,
        dialog_hook_context=dialog_hook_context,
        effects=effects,
    )


def _execute_patch_plan_card(decision: PlanPolicyDecision) -> tuple[str, dict] | None:
    patch = decision.payload if isinstance(decision.payload, dict) else {}
    if not patch:
        return None
    return "plan_card", patch


def _execute_dialog_hook(db, *, user_id: int, decision: PlanPolicyDecision) -> list[dict] | None:
    payload = decision.payload if isinstance(decision.payload, dict) else {}
    scenario = str(payload.get("scenario") or "").strip()
    trigger = str(payload.get("trigger") or "").strip()
    if not scenario or not trigger:
        return None
    context = payload.get("context") if isinstance(payload.get("context"), dict) else {}
    try:
        from app.services.plan.dialog_hooks import build_plan_dialog_hook_content

        return build_plan_dialog_hook_content(
            db,
            user_id=user_id,
            scenario=scenario,
            trigger=trigger,
            context=context,
        )
    except Exception:
        return None


def execute_policy_result(db, *, user_id: int, result: PlanPolicyResult) -> PlanPolicyExecution:
    """Convert policy decisions into card-action follow-up data.

    The executor deliberately does not write messages or events. It only returns
    data that the existing card action service already knows how to persist.
    """

    follow_up_messages: list[list[dict]] = []
    follow_up_card_type_patches: list[tuple[str, dict]] = []
    summary_payload_patch: dict[str, Any] = {}
    executed_decisions: list[dict[str, Any]] = []

    for decision in result.decisions:
        record: dict[str, Any] = {
            "type": decision.type,
            "reason": decision.reason,
            "executed": False,
        }
        if decision.type == "patch_plan_card":
            patch = _execute_patch_plan_card(decision)
            if patch is not None:
                follow_up_card_type_patches.append(patch)
                record["executed"] = True
                record["target"] = patch[0]
        elif decision.type == "emit_dialog_hook":
            content = _execute_dialog_hook(db, user_id=user_id, decision=decision)
            if content is not None:
                follow_up_messages.append(content)
                record["executed"] = True
                record["message_parts"] = len(content)
        elif decision.type == "suggest_review_task":
            next_suggestion = str(decision.payload.get("next_suggestion") or "").strip()
            if next_suggestion and next_suggestion != DEFAULT_NEXT_SUGGESTION:
                summary_payload_patch["next_suggestion"] = next_suggestion
                record["executed"] = True
                record["target"] = "session_summary"
            candidate = decision.payload.get("review_task_candidate")
            if isinstance(candidate, dict) and _string_list(candidate.get("question_uids")):
                candidate_payload = dict(candidate)
                if next_suggestion:
                    candidate_payload["next_suggestion"] = next_suggestion
                row = upsert_review_task_candidate(db, user_id=user_id, payload=candidate_payload)
                if row is not None:
                    record["candidate_id"] = str(row.id)
                    record["candidate_status"] = row.status
                    record["executed"] = True
                    record["target"] = "plan_adjustment_candidate"
                    if row.status == "pending":
                        summary_payload_patch["review_task_candidate"] = serialize_plan_candidate(row)
                        record["summary_target"] = "session_summary"
        elif decision.type == "update_learning_focus":
            record["executed"] = True
            record["target"] = "learning_focus"
        executed_decisions.append(record)

    return PlanPolicyExecution(
        follow_up_messages=follow_up_messages,
        follow_up_card_type_patches=follow_up_card_type_patches,
        summary_payload_patch=summary_payload_patch,
        executed_decisions=executed_decisions,
    )
