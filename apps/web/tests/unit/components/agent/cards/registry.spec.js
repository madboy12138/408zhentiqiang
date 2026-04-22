import { describe, expect, it } from 'vitest'

import DailyRetrospectiveCard from '../../../../../src/components/agent/cards/DailyRetrospectiveCard.vue'
import ConceptExplanationCard from '../../../../../src/components/agent/cards/ConceptExplanationCard.vue'
import HomeAskAgentCard from '../../../../../src/components/agent/cards/HomeAskAgentCard.vue'
import { resolveCardRenderer } from '../../../../../src/components/agent/cards/registry.js'

describe('agent card registry', () => {
  it('resolves the concept explanation card renderer', () => {
    expect(
      resolveCardRenderer({
        card_type: 'concept_explanation_card',
        card_version: '1.0'
      })
    ).toBe(ConceptExplanationCard)
  })

  it('resolves the daily retrospective card renderer', () => {
    expect(
      resolveCardRenderer({
        card_type: 'daily_retrospective',
        card_version: '1.0'
      })
    ).toBe(DailyRetrospectiveCard)
  })

  it('resolves the home ask agent card renderer', () => {
    expect(
      resolveCardRenderer({
        card_type: 'home_ask_agent_card',
        card_version: '1.0'
      })
    ).toBe(HomeAskAgentCard)
  })

  it('returns null for unsupported card types', () => {
    expect(
      resolveCardRenderer({
        card_type: 'unknown_card',
        card_version: '1.0'
      })
    ).toBeNull()
  })
})
