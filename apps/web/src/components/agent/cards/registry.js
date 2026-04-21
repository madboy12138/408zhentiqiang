import DiagnosticTestCard from './DiagnosticTestCard.vue'
import GreetingCard from './GreetingCard.vue'
import OnboardingWelcomeCard from './OnboardingWelcomeCard.vue'
import PlanCard from './PlanCard.vue'
import PracticeQuestionCard from './PracticeQuestionCard.vue'
import PracticeSummaryCard from './PracticeSummaryCard.vue'
import SelfAssessmentCard from './SelfAssessmentCard.vue'

const CARD_REGISTRY = new Map([
  ['diagnostic_test:1', DiagnosticTestCard],
  ['greeting:1', GreetingCard],
  ['onboarding_welcome:1', OnboardingWelcomeCard],
  ['plan_card:1', PlanCard],
  ['practice_question:1', PracticeQuestionCard],
  ['practice_summary:1', PracticeSummaryCard],
  ['self_assessment:1', SelfAssessmentCard]
])

export function resolveCardRenderer(card = {}) {
  const cardType = String(card?.card_type || '').trim()
  const versionMajor = String(card?.card_version || '1').split('.')[0] || '1'
  return CARD_REGISTRY.get(`${cardType}:${versionMajor}`) || null
}
