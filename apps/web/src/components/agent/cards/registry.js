import DiagnosticTestCard from './DiagnosticTestCard.vue'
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
import PlanAdjustmentCard from './PlanAdjustmentCard.vue'

const CARD_REGISTRY = new Map([
  ['concept_explanation_card:1', ConceptExplanationCard],
  ['diagnostic_test:1', DiagnosticTestCard],
  ['plan_adjustment_card:1', PlanAdjustmentCard],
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

export function listRegisteredCardTypes() {
  return Array.from(new Set(Array.from(CARD_REGISTRY.keys()).map((key) => key.split(':')[0]))).sort()
}

export function resolveCardRenderer(card = {}) {
  const cardType = String(card?.card_type || '').trim()
  const versionMajor = String(card?.card_version || '1').split('.')[0] || '1'
  return CARD_REGISTRY.get(`${cardType}:${versionMajor}`) || null
}
