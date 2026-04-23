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

  it('stores chips deltas as message parts', () => {
    store.handleStreamEvent('message.start', { message_id: 'message-chips', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent('content.delta', { index: 0, type: 'text', text: '欢迎' }, { eventId: '2' })
    store.handleStreamEvent(
      'content.delta',
      {
        index: 1,
        type: 'chips',
        chips: {
          type: 'chips',
          chip_set_id: 'onboarding_target',
          suggestions: [{ id: 'target_408', label: '考研 408', value: '是,我要准备考研 408' }]
        }
      },
      { eventId: '3' }
    )
    store.handleStreamEvent('message.end', { message_id: 'message-chips' }, { eventId: '4' })

    expect(store.messages.value[0].parts).toEqual([
      { type: 'text', text: '欢迎' },
      {
        type: 'chips',
        chip_set_id: 'onboarding_target',
        suggestions: [{ id: 'target_408', label: '考研 408', value: '是,我要准备考研 408' }]
      }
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

  it('keeps daily retrospective top-level summary fields when patching card payloads', () => {
    store.handleStreamEvent('message.start', { message_id: 'message-2', role: 'assistant' }, { eventId: '5' })
    store.handleStreamEvent(
      'content.delta',
      {
        index: 0,
        type: 'card',
        card: {
          type: 'card',
          card_id: 'retro-1',
          card_type: 'daily_retrospective',
          card_version: '1.0',
          state: 'pending',
          payload: {
            retrospective_id: 'retro-1',
            local_date: '2026-04-21',
            status: 'pending',
            summary_error: '',
            segments: {
              header: { total_minutes: 92, activity_count: 17 },
              plan_completion: { rate: 0.6, tasks: [] },
              evidence: { practice: { session_count: 1 } },
              deviation: { aligned_pct: 0.82, ad_hoc_pct: 0.18, deviation_point_ids: [] },
              mastery: { top_improved: [], top_dropped: [] },
              wrong_book: { added_count: 3 },
              streak: { current_streak_days: 4, longest_streak_days: 7 }
            },
            agent_summary: null,
            next_day_suggestions: []
          },
          actions: [{ action_id: 'generate_next_day_plan' }, { action_id: 'skip_next_plan' }]
        }
      },
      { eventId: '6' }
    )

    store.handleStreamEvent(
      'card.update',
      {
        card_id: 'retro-1',
        patch: {
          state: 'active',
          payload: {
            agent_summary: {
              affirmation: '完成度不错',
              issue: '错题还可以再收一收',
              suggestion: '明天先复习再练习'
            },
            next_day_suggestions: ['先复习错题']
          }
        }
      },
      { eventId: '7' }
    )

    const card = store.messages.value[0].parts[0]
    expect(card.state).toBe('active')
    expect(card.payload.agent_summary.affirmation).toBe('完成度不错')
    expect(card.payload.next_day_suggestions).toEqual(['先复习错题'])
    expect(card.payload.segments.header.total_minutes).toBe(92)
  })
})
