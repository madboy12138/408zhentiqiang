import { describe, expect, it } from 'vitest'

import { groupMessageParts } from '../../../../src/components/agent/messageBlocks.js'

describe('groupMessageParts', () => {
  it('returns empty array when parts is missing or invalid', () => {
    expect(groupMessageParts(undefined)).toEqual([])
    expect(groupMessageParts(null)).toEqual([])
    expect(groupMessageParts('not-an-array')).toEqual([])
  })

  it('wraps a single non-card part in a single block', () => {
    const blocks = groupMessageParts([{ type: 'text', text: 'hello' }])
    expect(blocks).toHaveLength(1)
    expect(blocks[0].type).toBe('single')
    expect(blocks[0].part.type).toBe('text')
  })

  it('groups consecutive cards into one cards block', () => {
    const parts = [
      { type: 'card', card_id: 'c1', card_type: 'plan_card' },
      { type: 'card', card_id: 'c2', card_type: 'diagnostic_test' },
      { type: 'card', card_id: 'c3', card_type: 'concept_explanation_card' }
    ]
    const blocks = groupMessageParts(parts)
    expect(blocks).toHaveLength(1)
    expect(blocks[0].type).toBe('cards')
    expect(blocks[0].items.map((c) => c.card_id)).toEqual(['c1', 'c2', 'c3'])
  })

  it('splits cards across non-card parts into separate blocks', () => {
    const parts = [
      { type: 'text', text: '解释如下' },
      { type: 'card', card_id: 'c1', card_type: 'plan_card' },
      { type: 'card', card_id: 'c2', card_type: 'diagnostic_test' },
      { type: 'tool_call', tool_call_id: 't1' },
      { type: 'card', card_id: 'c3', card_type: 'concept_explanation_card' }
    ]
    const blocks = groupMessageParts(parts)
    expect(blocks.map((b) => b.type)).toEqual(['single', 'cards', 'single', 'cards'])
    expect(blocks[1].items).toHaveLength(2)
    expect(blocks[3].items).toHaveLength(1)
  })
})
