from app.cards.practice_question import PRACTICE_QUESTION_CARD_TYPE
from app.cards.review_question import REVIEW_QUESTION_CARD_TYPE
from app.services.handlers.base import CardActionHandler
from app.services.handlers.daily_retrospective import (
    DailyRetrospectiveAddReflectionHandler,
    DailyRetrospectiveAdoptPlanCandidateHandler,
    DailyRetrospectiveDismissPlanCandidateHandler,
    DailyRetrospectiveGenerateNextDayPlanHandler,
    DailyRetrospectiveSkipNextPlanHandler,
)
from app.services.handlers.diagnostic_test import DiagnosticTestSubmitHandler
from app.services.handlers.plan_card import (
    PlanCardAdoptHandler,
    PlanCardRegenerateHandler,
    PlanCardRolloverDecisionHandler,
    PlanCardTaskStatusHandler,
)
from app.services.handlers.plan_adjustment_card import (
    PlanAdjustmentAdoptCandidateHandler,
    PlanAdjustmentDismissCandidateHandler,
)
from app.services.handlers.question_card import QuestionCardAskAgentHandler, QuestionCardSubmitHandler
from app.services.handlers.self_assessment import SelfAssessmentSubmitHandler
from app.services.handlers.session_summary import SessionSummaryAdoptReviewSuggestionHandler
from app.services.handlers.wrong_book_card import WrongBookCardStartReviewHandler

_REGISTRY: dict[tuple[str, str], CardActionHandler] = {}


def register(handler: CardActionHandler) -> None:
    _REGISTRY[(handler.card_type, handler.action_id)] = handler


def register_under(handler: CardActionHandler, card_type: str) -> None:
    _REGISTRY[(card_type, handler.action_id)] = handler


def resolve(card_type: str, action_id: str) -> CardActionHandler | None:
    return _REGISTRY.get((card_type, action_id))


register(SelfAssessmentSubmitHandler())
register(DiagnosticTestSubmitHandler())
register(PlanCardAdoptHandler())
register(PlanCardRegenerateHandler())
register(PlanCardTaskStatusHandler())
register(PlanCardRolloverDecisionHandler())
register(PlanAdjustmentAdoptCandidateHandler())
register(PlanAdjustmentDismissCandidateHandler())
register(WrongBookCardStartReviewHandler())
register(DailyRetrospectiveAddReflectionHandler())
register(DailyRetrospectiveSkipNextPlanHandler())
register(DailyRetrospectiveGenerateNextDayPlanHandler())
register(DailyRetrospectiveAdoptPlanCandidateHandler())
register(DailyRetrospectiveDismissPlanCandidateHandler())
register(SessionSummaryAdoptReviewSuggestionHandler())

# v2.3 question_card: 注册到合并后的 type，并对历史 DB 行（旧 practice/review_question card_type）保留兜底。
_question_submit = QuestionCardSubmitHandler()
_question_ask_agent = QuestionCardAskAgentHandler()
for _legacy_type in (
    QuestionCardSubmitHandler.card_type,
    PRACTICE_QUESTION_CARD_TYPE,
    REVIEW_QUESTION_CARD_TYPE,
):
    register_under(_question_submit, _legacy_type)
    register_under(_question_ask_agent, _legacy_type)

__all__ = ["CardActionHandler", "register", "register_under", "resolve"]
