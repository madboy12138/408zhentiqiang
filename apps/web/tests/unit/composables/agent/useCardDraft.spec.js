import { describe, expect, it } from 'vitest'
import { ref } from 'vue'

import {
  buildCardDraftKey,
  buildLegacyDiagnosticDraftKey,
  migrateLegacyDraft,
  useCardDraft
} from '../../../../src/composables/agent/useCardDraft.js'

describe('useCardDraft', () => {
  it('builds the standard card draft key', () => {
    expect(buildCardDraftKey('diagnostic_test', 'card-1')).toBe('agent:card-draft:diagnostic_test:card-1')
    expect(buildLegacyDiagnosticDraftKey('card-1', 'test-1')).toBe('agent:diagnostic:draft:card-1:test-1')
  })

  it('migrates legacy diagnostic drafts once', () => {
    const legacyKey = buildLegacyDiagnosticDraftKey('card-1', 'test-1')
    const targetKey = buildCardDraftKey('diagnostic_test', 'card-1')
    localStorage.setItem(legacyKey, JSON.stringify({ answers: { q1: 'A' } }))

    expect(migrateLegacyDraft({ legacyKey, targetKey })).toBe(true)
    expect(localStorage.getItem(legacyKey)).toBeNull()
    expect(JSON.parse(localStorage.getItem(targetKey))).toEqual({ answers: { q1: 'A' } })
  })

  it('reads, writes, clears, and recovers from damaged JSON', () => {
    const cardType = ref('self_assessment')
    const cardId = ref('card-2')
    const draft = useCardDraft({ cardType, cardId })

    draft.writeDraft({ entries: { DS: 'basic' } })
    expect(draft.readDraft()).toEqual({ entries: { DS: 'basic' } })

    localStorage.setItem(draft.draftKey.value, '{bad-json')
    expect(draft.readDraft()).toBeNull()
    expect(localStorage.getItem(draft.draftKey.value)).toBeNull()

    draft.writeDraft({ entries: { CO: 'advanced' } })
    draft.clearDraft()
    expect(localStorage.getItem(draft.draftKey.value)).toBeNull()
  })
})
