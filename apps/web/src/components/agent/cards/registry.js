import DiagnosticTestCard from './DiagnosticTestCard.vue'
import GreetingCard from './GreetingCard.vue'
import HomeAskAgentCard from './HomeAskAgentCard.vue'
import OnboardingWelcomeCard from './OnboardingWelcomeCard.vue'
import PlanCard from './PlanCard.vue'
import QuestionCard from './QuestionCard.vue'
import ReviewQuestionCard from './ReviewQuestionCard.vue'
import ReviewSummaryCard from './ReviewSummaryCard.vue'
import PracticeQuestionCard from './PracticeQuestionCard.vue'
import PracticeSummaryCard from './PracticeSummaryCard.vue'
import SessionSummaryCard from './SessionSummaryCard.vue'
import WrongBookCard from './WrongBookCard.vue'
import SelfAssessmentCard from './SelfAssessmentCard.vue'
import DailyRetrospectiveCard from './DailyRetrospectiveCard.vue'
import ConceptExplanationCard from './ConceptExplanationCard.vue'

const CARD_REGISTRY = new Map([
  ['concept_explanation_card:1', ConceptExplanationCard],
  ['diagnostic_test:1', DiagnosticTestCard],
  ['greeting:1', GreetingCard],
  ['home_ask_agent_card:1', HomeAskAgentCard],
  ['onboarding_welcome:1', OnboardingWelcomeCard],
  ['plan_card:1', PlanCard],
  ['question_card:1', QuestionCard],
  ['review_question:1', ReviewQuestionCard],
  ['review_summary:1', ReviewSummaryCard],
  ['practice_question:1', PracticeQuestionCard],
  ['practice_summary:1', PracticeSummaryCard],
  ['session_summary:1', SessionSummaryCard],
  ['wrong_book_card:1', WrongBookCard],
  ['self_assessment:1', SelfAssessmentCard],
  ['daily_retrospective:1', DailyRetrospectiveCard]
])

export function resolveCardRenderer(card = {}) {
  const cardType = String(card?.card_type || '').trim()
  const versionMajor = String(card?.card_version || '1').split('.')[0] || '1'
  return CARD_REGISTRY.get(`${cardType}:${versionMajor}`) || null
}
