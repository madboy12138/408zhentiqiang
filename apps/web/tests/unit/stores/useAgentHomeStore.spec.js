import { beforeEach, describe, expect, it } from 'vitest'

describe('useAgentHomeStore', () => {
  let store

  beforeEach(async () => {
    const module = await import('../../../src/stores/useAgentHomeStore.js')
    store = module.useAgentHomeStore()
    store.resetForSessionChange()
  })

  it('stores text and card deltas as message parts', () => {
    store.handleStreamEvent('message.start', { message_id: 'message-1', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent('content.delta', { index: 0, type: 'text', text: '欢迎' }, { eventId: '2' })
    store.handleStreamEvent(
      'content.delta',
      {
        index: 1,
        type: 'card',
        card: {
          type: 'card',
          card_id: 'card-1',
          card_type: 'self_assessment',
          card_version: '1.0',
          state: 'active',
          payload: { subjects: ['DS', 'CO', 'OS', 'CN'], entries: {} },
          actions: [{ action_id: 'submit' }]
        }
      },
      { eventId: '3' }
    )
    store.handleStreamEvent('message.end', { message_id: 'message-1' }, { eventId: '4' })

    expect(store.lastEventId.value).toBe('4')
    expect(store.messages.value).toHaveLength(1)
    expect(store.messages.value[0].text).toBe('欢迎')
    expect(store.messages.value[0].parts).toEqual([
      { type: 'text', text: '欢迎' },
      expect.objectContaining({
        type: 'card',
        card_id: 'card-1',
        card_type: 'self_assessment',
        state: 'active'
      })
    ])
  })

  it('applies card.update patches to an existing card part', () => {
    store.handleStreamEvent('message.start', { message_id: 'message-1', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent(
      'content.delta',
      {
        index: 0,
        type: 'card',
        card: {
          type: 'card',
          card_id: 'card-1',
          card_type: 'self_assessment',
          card_version: '1.0',
          state: 'active',
          payload: { subjects: ['DS', 'CO', 'OS', 'CN'], entries: {} },
          actions: [{ action_id: 'submit' }]
        }
      },
      { eventId: '2' }
    )

    store.handleStreamEvent(
      'card.update',
      {
        card_id: 'card-1',
        patch: {
          state: 'completed',
          payload: {
            entries: {
              DS: { level: 'basic', notes: null }
            }
          },
          actions: []
        }
      },
      { eventId: '3' }
    )

    const card = store.messages.value[0].parts[0]
    expect(card.state).toBe('completed')
    expect(card.actions).toEqual([])
    expect(card.payload.entries.DS.level).toBe('basic')
  })
})
