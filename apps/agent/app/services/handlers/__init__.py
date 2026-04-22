from app.services.handlers.base import CardActionHandler
from app.services.handlers.daily_retrospective import (
    DailyRetrospectiveAddReflectionHandler,
    DailyRetrospectiveGenerateNextDayPlanHandler,
    DailyRetrospectiveSkipNextPlanHandler,
)
from app.services.handlers.diagnostic_test import DiagnosticTestSubmitHandler
from app.services.handlers.home_ask_agent_card import HomeAskAgentCardAskAgentHandler
from app.services.handlers.plan_card import PlanCardAdoptHandler, PlanCardRegenerateHandler
from app.services.handlers.practice_question import PracticeQuestionAskAgentHandler, PracticeQuestionSubmitHandler
from app.services.handlers.review_question import ReviewQuestionAskAgentHandler, ReviewQuestionSubmitHandler
from app.services.handlers.self_assessment import SelfAssessmentSubmitHandler
from app.services.handlers.wrong_book_card import WrongBookCardStartReviewHandler

_REGISTRY: dict[tuple[str, str], CardActionHandler] = {}


def register(handler: CardActionHandler) -> None:
    _REGISTRY[(handler.card_type, handler.action_id)] = handler


def resolve(card_type: str, action_id: str) -> CardActionHandler | None:
    return _REGISTRY.get((card_type, action_id))


register(SelfAssessmentSubmitHandler())
register(DiagnosticTestSubmitHandler())
register(PlanCardAdoptHandler())
register(PlanCardRegenerateHandler())
register(PracticeQuestionSubmitHandler())
register(PracticeQuestionAskAgentHandler())
register(ReviewQuestionSubmitHandler())
register(ReviewQuestionAskAgentHandler())
register(WrongBookCardStartReviewHandler())
register(HomeAskAgentCardAskAgentHandler())
register(DailyRetrospectiveAddReflectionHandler())
register(DailyRetrospectiveSkipNextPlanHandler())
register(DailyRetrospectiveGenerateNextDayPlanHandler())

__all__ = ["CardActionHandler", "register", "resolve"]
