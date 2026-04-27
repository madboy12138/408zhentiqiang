from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal


PlanPolicyDecisionType = Literal["mark_task_done", "emit_dialog_hook", "patch_plan_card", "no_op"]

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


def _low_practice_decision(context: dict[str, Any]) -> PlanPolicyDecision | None:
    accuracy = _practice_accuracy(context)
    if accuracy is None or accuracy >= LOW_PRACTICE_SCORE_THRESHOLD:
        return None
    practice_result = context.get("practice_result") if isinstance(context.get("practice_result"), dict) else {}
    return PlanPolicyDecision(
        type="emit_dialog_hook",
        reason="low_practice_score",
        payload={
            "scenario": "low_practice_score",
            "trigger": "learning_activity_created",
            "context": {"practice_result": dict(practice_result)},
        },
    )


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

    low_practice = _low_practice_decision(policy_context)
    dialog_hook_context = None
    if low_practice is not None:
        decisions.append(low_practice)
        dialog_hook_context = low_practice.payload.get("context") if isinstance(low_practice.payload, dict) else None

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
        executed_decisions.append(record)

    return PlanPolicyExecution(
        follow_up_messages=follow_up_messages,
        follow_up_card_type_patches=follow_up_card_type_patches,
        executed_decisions=executed_decisions,
    )
