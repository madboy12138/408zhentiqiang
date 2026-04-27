from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select

from app.core.config import settings
from app.core.time import now_utc
from app.services.plan.candidates import (
    CONSECUTIVE_LOW_SCORE_SOURCE,
    LOAD_REDUCTION_CANDIDATE_KIND,
    ROLLOVER_LOAD_REDUCTION_SOURCE,
    REVIEW_TASK_CANDIDATE_SOURCE,
    WRONG_BOOK_BACKLOG_SOURCE,
    serialize_plan_candidate,
    upsert_load_reduction_candidate,
    upsert_review_task_candidate,
)

PlanPolicyDecisionType = Literal[
    "mark_task_done",
    "emit_dialog_hook",
    "patch_plan_card",
    "suggest_review_task",
    "suggest_load_reduction",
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
WRONG_BOOK_DUE_BACKLOG_THRESHOLD = 10
WRONG_BOOK_OPEN_BACKLOG_THRESHOLD = 30
CONSECUTIVE_LOW_SCORE_COUNT = 2
LOAD_REDUCTION_MAX_SKIP_TASKS = 2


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


def _tomorrow_policy_payload() -> dict[str, str]:
    return {"target_date_policy": "tomorrow"}


def _today_shanghai_iso() -> str:
    return now_utc().astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat()


def _question_limit() -> int:
    return max(1, min(int(settings.review_questions_per_session or 10), 50))


def _review_candidate_decision(*, reason: str, candidate: dict[str, Any], next_suggestion: str) -> PlanPolicyDecision:
    return PlanPolicyDecision(
        type="suggest_review_task",
        reason=reason,
        payload={
            "source": candidate.get("source"),
            "question_uids": _string_list(candidate.get("question_uids")),
            "point_ids": _string_list(candidate.get("point_ids")),
            "title": candidate.get("title"),
            "estimated_minutes": candidate.get("estimated_minutes"),
            "target_date_policy": candidate.get("target_date_policy"),
            "next_suggestion": next_suggestion,
            "review_task_candidate": candidate,
        },
    )


def _wrong_book_backlog_decision(db, *, user_id: int) -> PlanPolicyDecision | None:
    from app.models import Question, WrongBookItem
    from app.services.review_selection import count_due_review_items, count_open_review_items

    current = now_utc()
    due_today = count_due_review_items(db, user_id=user_id, now=current)
    open_total = count_open_review_items(db, user_id=user_id)
    if due_today < WRONG_BOOK_DUE_BACKLOG_THRESHOLD and open_total < WRONG_BOOK_OPEN_BACKLOG_THRESHOLD:
        return None

    limit = _question_limit()
    due_items = db.scalars(
        select(WrongBookItem)
        .join(Question, Question.question_uid == WrongBookItem.question_uid)
        .where(
            and_(
                WrongBookItem.user_id == user_id,
                WrongBookItem.mastered.is_(False),
                WrongBookItem.removed_at.is_(None),
                WrongBookItem.next_review_at.is_not(None),
                WrongBookItem.next_review_at <= current,
                Question.answer_type == "single_choice",
            )
        )
        .order_by(WrongBookItem.next_review_at.asc(), WrongBookItem.last_triggered_at.asc(), WrongBookItem.id.asc())
        .limit(limit)
        .with_for_update()
    ).all()
    selected = list(due_items)
    if len(selected) < limit and open_total >= WRONG_BOOK_OPEN_BACKLOG_THRESHOLD:
        selected_uids = {item.question_uid for item in selected}
        extra_items = db.scalars(
            select(WrongBookItem)
            .join(Question, Question.question_uid == WrongBookItem.question_uid)
            .where(
                and_(
                    WrongBookItem.user_id == user_id,
                    WrongBookItem.mastered.is_(False),
                    WrongBookItem.removed_at.is_(None),
                    Question.answer_type == "single_choice",
                    WrongBookItem.question_uid.not_in(selected_uids or {"__none__"}),
                )
            )
            .order_by(WrongBookItem.last_triggered_at.asc(), WrongBookItem.id.asc())
            .limit(limit - len(selected))
            .with_for_update()
        ).all()
        selected.extend(extra_items)
    question_uids = _dedupe([item.question_uid for item in selected])
    if not question_uids:
        return None

    point_ids = _wrong_question_point_ids(db, wrong_question_uids=question_uids)
    next_suggestion = "错题本已积压，建议明天安排一次集中复习。"
    candidate = {
        "source": WRONG_BOOK_BACKLOG_SOURCE,
        "source_ref_type": "wrong_book_backlog",
        "source_ref_id": _today_shanghai_iso(),
        "signal_date": _today_shanghai_iso(),
        "section": "DS",
        "question_uids": question_uids,
        "wrong_question_uids": question_uids,
        "point_ids": point_ids,
        "title": "清理错题积压",
        "estimated_minutes": 30,
        **_tomorrow_policy_payload(),
        "next_suggestion": next_suggestion,
        "metrics": {
            "due_today": due_today,
            "open_total": open_total,
            "threshold_due": WRONG_BOOK_DUE_BACKLOG_THRESHOLD,
            "threshold_open": WRONG_BOOK_OPEN_BACKLOG_THRESHOLD,
        },
    }
    return _review_candidate_decision(reason="wrong_book_backlog", candidate=candidate, next_suggestion=next_suggestion)


def _consecutive_low_score_decision(db, *, user_id: int) -> PlanPolicyDecision | None:
    from app.models import PracticeSession, QuestionAttempt

    sessions = db.scalars(
        select(PracticeSession)
        .where(
            and_(
                PracticeSession.user_id == user_id,
                PracticeSession.status == "finished",
                PracticeSession.total_questions > 0,
            )
        )
        .order_by(PracticeSession.finished_at.desc(), PracticeSession.started_at.desc())
        .limit(CONSECUTIVE_LOW_SCORE_COUNT)
        .with_for_update()
    ).all()
    if len(sessions) < CONSECUTIVE_LOW_SCORE_COUNT:
        return None
    accuracies = [int(session.correct_count or 0) / int(session.total_questions or 1) for session in sessions]
    if any(accuracy >= LOW_PRACTICE_SCORE_THRESHOLD for accuracy in accuracies):
        return None

    session_ids = [session.id for session in sessions]
    wrong_question_uids = db.scalars(
        select(QuestionAttempt.question_uid)
        .where(and_(QuestionAttempt.session_id.in_(session_ids), QuestionAttempt.correct.is_(False)))
        .order_by(QuestionAttempt.submitted_at.asc(), QuestionAttempt.sequence_number.asc())
    ).all()
    question_uids = _dedupe([str(uid) for uid in wrong_question_uids], limit=_question_limit())
    if not question_uids:
        return None

    point_ids = _wrong_question_point_ids(db, wrong_question_uids=question_uids)
    latest = sessions[0]
    next_suggestion = "最近两次练习都偏低，建议明天安排一次聚合错题复盘。"
    candidate = {
        "source": CONSECUTIVE_LOW_SCORE_SOURCE,
        "source_ref_type": "practice_streak",
        "source_ref_id": str(latest.id),
        "latest_session_id": str(latest.id),
        "session_ids": [str(session.id) for session in sessions],
        "section": _normalize_section(latest.section),
        "question_uids": question_uids,
        "wrong_question_uids": question_uids,
        "point_ids": point_ids,
        "title": "连续低分复盘",
        "estimated_minutes": 30,
        **_tomorrow_policy_payload(),
        "next_suggestion": next_suggestion,
        "metrics": {
            "session_ids": [str(session.id) for session in sessions],
            "accuracies": [round(accuracy, 3) for accuracy in accuracies],
            "threshold": LOW_PRACTICE_SCORE_THRESHOLD,
        },
    }
    return _review_candidate_decision(reason="consecutive_low_score", candidate=candidate, next_suggestion=next_suggestion)


def _load_reduction_decision(db, *, user_id: int) -> PlanPolicyDecision | None:
    from app.models import PlanTask, StudyPlan

    plan = db.scalar(
        select(StudyPlan)
        .where(and_(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True)))
        .order_by(StudyPlan.generated_at.desc())
        .with_for_update()
    )
    if plan is None:
        return None

    rollover_count = int(
        db.scalar(
            select(func.count())
            .select_from(PlanTask)
            .where(
                and_(
                    PlanTask.plan_id == plan.id,
                    PlanTask.user_id == user_id,
                    PlanTask.task_source == "rollover",
                    PlanTask.status.in_(["pending", "in_progress", "rolled_over"]),
                    PlanTask.completed_at.is_(None),
                    PlanTask.manual_completed_at.is_(None),
                    PlanTask.skipped_at.is_(None),
                )
            )
        )
        or 0
    )
    if rollover_count <= 0:
        return None

    priority = {"lecture": 0, "mock_exam": 1, "practice": 2}
    candidates = db.scalars(
        select(PlanTask)
        .where(
            and_(
                PlanTask.plan_id == plan.id,
                PlanTask.user_id == user_id,
                PlanTask.task_source == "auto",
                PlanTask.status == "pending",
                PlanTask.completed_at.is_(None),
                PlanTask.manual_completed_at.is_(None),
                PlanTask.skipped_at.is_(None),
                PlanTask.task_type.in_(["lecture", "mock_exam", "practice"]),
                or_(PlanTask.source.is_(None), ~PlanTask.source.like("plan_policy_%")),
            )
        )
        .order_by(PlanTask.date.asc(), PlanTask.sort_order.asc(), PlanTask.created_at.asc())
        .with_for_update()
    ).all()
    filtered = [
        task
        for task in candidates
        if not (
            isinstance(task.ref_json, dict)
            and str(task.ref_json.get("source") or "").startswith("plan_policy_")
        )
    ]
    selected = sorted(filtered, key=lambda task: (priority.get(str(task.task_type), 99), task.date, int(task.sort_order or 0)))[
        :LOAD_REDUCTION_MAX_SKIP_TASKS
    ]
    if not selected:
        return None

    today = now_utc().astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat()
    affected_task_ids = [str(task.id) for task in selected]
    affected_task_titles = [str(task.title) for task in selected]
    estimated_delta = sum(int(task.estimated_minutes or 0) for task in selected)
    next_suggestion = "已有补做压力，建议跳过低优先级任务，先把关键任务补齐。"
    payload = {
        "kind": LOAD_REDUCTION_CANDIDATE_KIND,
        "source": ROLLOVER_LOAD_REDUCTION_SOURCE,
        "source_ref_type": "active_plan_rollover",
        "source_ref_id": f"{plan.id}:{today}",
        "target_date_policy": "today",
        "title": "为补做任务减负",
        "next_suggestion": next_suggestion,
        "affected_task_ids": affected_task_ids,
        "skip_task_ids": affected_task_ids,
        "affected_task_titles": affected_task_titles,
        "estimated_minutes_delta": estimated_delta,
        "primary_action_label": "采纳减负",
        "metrics": {
            "rollover_task_count": rollover_count,
            "skipped_task_count": len(selected),
            "estimated_minutes_delta": estimated_delta,
        },
    }
    return PlanPolicyDecision(
        type="suggest_load_reduction",
        reason="rollover_load_reduction",
        payload=payload,
    )


def evaluate_plan_adjustment_signals(db, *, user_id: int) -> PlanPolicyResult:
    decisions = [
        decision
        for decision in (
            _wrong_book_backlog_decision(db, user_id=user_id),
            _consecutive_low_score_decision(db, user_id=user_id),
            _load_reduction_decision(db, user_id=user_id),
        )
        if decision is not None
    ]
    if not decisions:
        decisions = [
            PlanPolicyDecision(
                type="no_op",
                reason="plan_adjustment_signals_noop",
                payload={},
            )
        ]
    effects = {decision.reason: decision.payload for decision in decisions if decision.type != "no_op"}
    return PlanPolicyResult(decisions=decisions, effects=effects)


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
        elif decision.type == "suggest_load_reduction":
            row = upsert_load_reduction_candidate(db, user_id=user_id, payload=decision.payload)
            if row is not None:
                record["candidate_id"] = str(row.id)
                record["candidate_status"] = row.status
                record["executed"] = True
                record["target"] = "plan_adjustment_candidate"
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
