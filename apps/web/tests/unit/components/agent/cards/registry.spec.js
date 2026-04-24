import { describe, expect, it } from 'vitest'

import DailyRetrospectiveCard from '../../../../../src/components/agent/cards/DailyRetrospectiveCard.vue'
import ConceptExplanationCard from '../../../../../src/components/agent/cards/ConceptExplanationCard.vue'
import QuestionCard from '../../../../../src/components/agent/cards/QuestionCard.vue'
import SessionSummaryCard from '../../../../../src/components/agent/cards/SessionSummaryCard.vue'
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

  it('resolves the question_card dispatcher (v2.3 merged type)', () => {
    expect(
      resolveCardRenderer({
        card_type: 'question_card',
        card_version: '1.0'
      })
    ).toBe(QuestionCard)
  })

  it('resolves the session_summary dispatcher (v2.3 merged type)', () => {
    expect(
      resolveCardRenderer({
        card_type: 'session_summary',
        card_version: '1.0'
      })
    ).toBe(SessionSummaryCard)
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
