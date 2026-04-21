import SelfAssessmentCard from './SelfAssessmentCard.vue'

const CARD_REGISTRY = new Map([
  ['self_assessment:1', SelfAssessmentCard]
])

export function resolveCardRenderer(card = {}) {
  const cardType = String(card?.card_type || '').trim()
  const versionMajor = String(card?.card_version || '1').split('.')[0] || '1'
  return CARD_REGISTRY.get(`${cardType}:${versionMajor}`) || null
}
