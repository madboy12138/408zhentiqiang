import { describe, expect, it } from 'vitest'
import { ref } from 'vue'

import {
  buildCardDraftKey,
  useCardDraft
} from '../../../../src/composables/agent/useCardDraft.js'

describe('useCardDraft', () => {
  it('builds the standard card draft key', () => {
    expect(buildCardDraftKey('diagnostic_test', 'card-1')).toBe('agent:card-draft:diagnostic_test:card-1')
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
