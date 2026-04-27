import { describe, expect, it } from 'vitest'

import DailyRetrospectiveCard from '../../../../../src/components/agent/cards/DailyRetrospectiveCard.vue'
import ConceptExplanationCard from '../../../../../src/components/agent/cards/ConceptExplanationCard.vue'
import PlanAdjustmentCard from '../../../../../src/components/agent/cards/PlanAdjustmentCard.vue'
import QuestionCard from '../../../../../src/components/agent/cards/QuestionCard.vue'
import SessionSummaryCard from '../../../../../src/components/agent/cards/SessionSummaryCard.vue'
import {
  listRegisteredCardTypes,
  resolveCardRenderer
} from '../../../../../src/components/agent/cards/registry.js'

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

  it('resolves the plan adjustment card renderer', () => {
    expect(
      resolveCardRenderer({
        card_type: 'plan_adjustment_card',
        card_version: '1.0'
      })
    ).toBe(PlanAdjustmentCard)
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

  it('keeps the runtime registry to the 13 current card types', () => {
    expect(listRegisteredCardTypes()).toEqual([
      'concept_explanation_card',
      'daily_retrospective',
      'diagnostic_test',
      'plan_adjustment_card',
      'plan_card',
      'practice_question',
      'practice_summary',
      'question_card',
      'review_question',
      'review_summary',
      'self_assessment',
      'session_summary',
      'wrong_book_card'
    ])
  })
})
