from __future__ import annotations

from typing import Any

from app.generators import (
    CompletedSelfAssessmentInput,
    DiagnosticCardInput,
    ExplanationGenerator,
    ExplanationInput,
    PendingPlanInput,
    PlanCardInput,
    PlanGenerationResultPatchInput,
    PlanGenerator,
    PracticeSummaryInput,
    QuestionGenerator,
    QuestionInput,
    QuestionSubmitPatchInput,
    RetrospectiveGenerator,
    RetrospectiveInput,
    ReviewSummaryInput,
    SelfAssessmentGenerator,
    SelfAssessmentInput,
    SummaryGenerator,
    WrongBookGenerator,
    WrongBookInput,
)
from app.orchestrator.state import AgentState


class GeneratorDispatchError(ValueError):
    pass


def _payload(state: AgentState) -> dict[str, Any]:
    value = state.get("generator_input") or {}
    if not isinstance(value, dict):
        raise GeneratorDispatchError("generator_input must be an object")
    return dict(value)


def _kind(data: dict[str, Any], default: str = "card") -> str:
    return str(data.pop("kind", data.pop("operation", default)) or default)


def _current_card(state: AgentState) -> dict | None:
    current = state.get("current_card")
    return current if isinstance(current, dict) else None


def _plan_update(data: dict[str, Any]) -> dict[str, Any]:
    kind = _kind(data)
    generator = PlanGenerator()
    if kind == "pending":
        return {"card": generator.generate_pending_card(PendingPlanInput.model_validate(data))}
    if kind == "pending_patch":
        clear_plan_fields = bool(data.pop("clear_plan_fields", False))
        return {
            "card_patch": generator.generate_pending_patch(
                PendingPlanInput.model_validate(data),
                clear_plan_fields=clear_plan_fields,
            )
        }
    if kind == "result_patch":
        return {
            "card_patch": generator.generate_result_patch(
                PlanGenerationResultPatchInput.model_validate(data)
            )
        }
    if kind != "card":
        raise GeneratorDispatchError(f"unsupported plan_card kind: {kind}")
    return {"card": generator.generate_plan_card(PlanCardInput.model_validate(data))}


def _question_update(target_card_type: str, data: dict[str, Any], state: AgentState) -> dict[str, Any]:
    kind = _kind(data)
    generator = QuestionGenerator()
    current_card = _current_card(state)
    if target_card_type == "diagnostic_test":
        if kind in {"completed_patch", "submit_patch"}:
            return {
                "card_patch": generator.generate_diagnostic_completed_patch(
                    DiagnosticCardInput.model_validate(data),
                    current_card=current_card,
                )
            }
        if kind != "card":
            raise GeneratorDispatchError(f"unsupported diagnostic_test kind: {kind}")
        return {"card": generator.generate_diagnostic_card(DiagnosticCardInput.model_validate(data))}

    if kind == "submit_patch":
        return {
            "card_patch": generator.generate_submit_patch(
                QuestionSubmitPatchInput.model_validate(data),
                current_card=current_card,
            )
        }
    if kind != "card":
        raise GeneratorDispatchError(f"unsupported question_card kind: {kind}")
    return {"card": generator.generate_question_card(QuestionInput.model_validate(data))}


def _summary_update(target_card_type: str, data: dict[str, Any]) -> dict[str, Any]:
    kind = _kind(data, default=str(data.get("mode") or target_card_type))
    generator = SummaryGenerator()
    if kind in {"review", "review_summary"}:
        return {"card": generator.generate_review_card(ReviewSummaryInput.model_validate(data))}
    if kind in {"practice", "practice_summary", "session_summary"}:
        return {"card": generator.generate_practice_card(PracticeSummaryInput.model_validate(data))}
    raise GeneratorDispatchError(f"unsupported session_summary kind: {kind}")


def _wrong_book_update(data: dict[str, Any], state: AgentState) -> dict[str, Any]:
    kind = _kind(data)
    generator = WrongBookGenerator()
    if kind == "patch":
        return {
            "card_patch": generator.generate_patch(
                WrongBookInput.model_validate(data),
                current_card=_current_card(state),
            )
        }
    if kind != "card":
        raise GeneratorDispatchError(f"unsupported wrong_book_card kind: {kind}")
    return {"card": generator.generate_card(WrongBookInput.model_validate(data))}


def _self_assessment_update(data: dict[str, Any], state: AgentState) -> dict[str, Any]:
    kind = _kind(data)
    generator = SelfAssessmentGenerator()
    if kind in {"completed_patch", "submit_patch"}:
        return {
            "card_patch": generator.generate_completed_patch(
                CompletedSelfAssessmentInput.model_validate(data),
                current_card=_current_card(state),
            )
        }
    if kind != "card":
        raise GeneratorDispatchError(f"unsupported self_assessment kind: {kind}")
    return {"card": generator.generate_card(SelfAssessmentInput.model_validate(data))}


def _retrospective_update(data: dict[str, Any], state: AgentState) -> dict[str, Any]:
    kind = _kind(data)
    generator = RetrospectiveGenerator()
    current_card = _current_card(state)
    if kind == "summary_patch":
        return {
            "card_patch": generator.generate_summary_patch(
                summary=data.get("summary") or {},
                suggestions=data.get("suggestions") or [],
                error_message=data.get("error_message"),
                current_card=current_card,
            )
        }
    if kind == "reflection_patch":
        return {
            "card_patch": generator.generate_reflection_patch(
                str(data.get("text") or ""),
                current_card=current_card,
            )
        }
    if kind == "completed_patch":
        return {"card_patch": generator.generate_completed_patch(current_card=current_card)}
    if kind == "next_plan_completed_patch":
        return {
            "card_patch": generator.generate_next_plan_completed_patch(
                tasks_added=int(data.get("tasks_added") or 0),
                rolled_count=int(data.get("rolled_count") or 0),
                current_card=current_card,
            )
        }
    if kind != "card":
        raise GeneratorDispatchError(f"unsupported daily_retrospective kind: {kind}")
    summary_error = data.pop("summary_error", None)
    return {
        "card": generator.generate_card(
            RetrospectiveInput.model_validate(data),
            summary_error=summary_error,
        )
    }


def generator_dispatch_node(state: AgentState) -> dict[str, Any]:
    if state.get("card") or state.get("cards") or state.get("card_patch"):
        return {}

    target = str(state.get("target_card_type") or "").strip()
    if not target:
        raise GeneratorDispatchError("target_card_type is required")
    data = _payload(state)

    if target == "plan_card":
        return _plan_update(data)
    if target in {"question_card", "practice_question", "review_question", "diagnostic_test"}:
        return _question_update(target, data, state)
    if target in {"session_summary", "practice_summary", "review_summary"}:
        return _summary_update(target, data)
    if target == "concept_explanation_card":
        return {"card": ExplanationGenerator().generate_card(ExplanationInput.model_validate(data))}
    if target == "wrong_book_card":
        return _wrong_book_update(data, state)
    if target == "daily_retrospective":
        return _retrospective_update(data, state)
    if target == "self_assessment":
        return _self_assessment_update(data, state)

    raise GeneratorDispatchError(f"unsupported target_card_type: {target}")
