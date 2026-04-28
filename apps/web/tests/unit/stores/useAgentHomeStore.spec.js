import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick, watch } from 'vue'

function installManualAnimationFrame() {
  const callbacks = []
  let now = 0
  vi.stubGlobal(
    'requestAnimationFrame',
    vi.fn((callback) => {
      callbacks.push(callback)
      return callbacks.length
    })
  )
  vi.stubGlobal(
    'cancelAnimationFrame',
    vi.fn((id) => {
      callbacks[id - 1] = null
    })
  )
  return {
    step(elapsedMs = 16) {
      now += elapsedMs
      const callback = callbacks.shift()
      if (typeof callback === 'function') {
        callback(now)
      }
    }
  }
}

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
          suggestions: [
            {
              id: 'target_408',
              label: '考研 408',
              value: '是,我要准备考研 408',
              description: '按 408 建档'
            }
          ]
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
        suggestions: [
          {
            id: 'target_408',
            label: '考研 408',
            value: '是,我要准备考研 408',
            description: '按 408 建档'
          }
        ]
      }
    ])
  })

  it('keeps complete assistant text in the typewriter queue after message.end', () => {
    const raf = installManualAnimationFrame()
    store.handleStreamEvent('message.start', { message_id: 'message-typewriter', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent(
      'content.delta',
      { index: 0, type: 'text', text_delta: '欢迎继续学习数据结构' },
      { eventId: '2' }
    )
    const part = store.messages.value[0].parts[0]

    expect(part.text).toBe('欢迎继续学习数据结构')
    expect(part.displayText).toBe('')

    store.handleStreamEvent('message.end', { message_id: 'message-typewriter', stop_reason: 'complete' }, { eventId: '3' })

    expect(store.messages.value[0].status).toBe('done')
    expect(part.displayText).toBe('')

    raf.step()
    expect(part.displayText).toBe('')

    raf.step(1000)
    expect(part.displayText).toBe(part.text)
  })

  it('updates text_delta display text through Vue reactivity', async () => {
    const raf = installManualAnimationFrame()
    store.handleStreamEvent('message.start', { message_id: 'message-reactive-typewriter', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent(
      'content.delta',
      { index: 0, type: 'text', text_delta: '欢迎使用 408 备考 Agent' },
      { eventId: '2' }
    )

    const seen = []
    const stop = watch(
      () => store.messages.value[0]?.parts[0]?.displayText,
      (value) => seen.push(value)
    )

    raf.step()
    raf.step(1000)
    await nextTick()
    stop()

    expect(store.messages.value[0].parts[0].displayText).toBe('欢迎使用 408 备考 Agent')
    expect(seen).toContain('欢迎使用 408 备考 Agent')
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

  it('preserves origin on a freshly delivered card so breadcrumbs can render', () => {
    store.handleStreamEvent('message.start', { message_id: 'message-origin', role: 'assistant' }, { eventId: '10' })
    store.handleStreamEvent(
      'content.delta',
      {
        index: 0,
        type: 'card',
        card: {
          type: 'card',
          card_id: 'plan-1',
          card_type: 'plan_card',
          card_version: '1.0',
          state: 'active',
          payload: { plan_id: 'plan-1', rationale: 'x', tasks: [] },
          actions: [],
          meta: { source: 'system' },
          origin: {
            type: 'single',
            refs: [
              { ref_type: 'diagnostic_test', ref_id: 'dt-1', label: '诊断结果', navigable: true }
            ],
            label: null
          }
        }
      },
      { eventId: '11' }
    )

    const card = store.messages.value[0].parts[0]
    expect(card.origin).toBeTruthy()
    expect(card.origin.type).toBe('single')
    expect(card.origin.refs).toHaveLength(1)
    expect(card.origin.refs[0]).toEqual({
      ref_type: 'diagnostic_test',
      ref_id: 'dt-1',
      label: '诊断结果',
      navigable: true
    })
  })

  it('applies card.update patches that include origin so breadcrumbs stay in sync', () => {
    store.handleStreamEvent('message.start', { message_id: 'message-origin-patch', role: 'assistant' }, { eventId: '20' })
    store.handleStreamEvent(
      'content.delta',
      {
        index: 0,
        type: 'card',
        card: {
          type: 'card',
          card_id: 'wrong-1',
          card_type: 'wrong_book_card',
          card_version: '1.0',
          state: 'active',
          payload: { due_today_count: 0, total_open_count: 1, recent_added_count: 0 },
          actions: [{ action_id: 'start_review' }],
          meta: { source: 'system' },
          origin: { type: 'analytical', refs: [], label: '错题本' }
        }
      },
      { eventId: '21' }
    )

    store.handleStreamEvent(
      'card.update',
      {
        card_id: 'wrong-1',
        patch: {
          payload: { due_today_count: 7, total_open_count: 7 },
          origin: { type: 'analytical', refs: [], label: '今日待复习 7 条错题' }
        }
      },
      { eventId: '22' }
    )

    const card = store.messages.value[0].parts[0]
    expect(card.payload.due_today_count).toBe(7)
    expect(card.origin.label).toBe('今日待复习 7 条错题')
  })

  it('coerces non-object origin on a card to null rather than dropping the field', () => {
    store.handleStreamEvent('message.start', { message_id: 'message-origin-null', role: 'assistant' }, { eventId: '30' })
    store.handleStreamEvent(
      'content.delta',
      {
        index: 0,
        type: 'card',
        card: {
          type: 'card',
          card_id: 'noorig-1',
          card_type: 'plan_card',
          card_version: '1.0',
          state: 'active',
          payload: { plan_id: 'p1', rationale: 'x', tasks: [] },
          actions: [],
          meta: {},
          origin: 'not-an-object'
        }
      },
      { eventId: '31' }
    )

    const card = store.messages.value[0].parts[0]
    expect(card).toHaveProperty('origin')
    expect(card.origin).toBeNull()
  })
})
