import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useAgentInlineStore } from '../../../src/stores/useAgentInlineStore.js'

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

describe('useAgentInlineStore', () => {
  let store

  beforeEach(() => {
    store = useAgentInlineStore()
    store.resetForSessionChange()
  })

  it('merges text deltas, appends followup actions, and finishes the active assistant message', () => {
    const raf = installManualAnimationFrame()
    store.handleStreamEvent(
      'message.start',
      {
        message_id: 'assistant-1',
        role: 'assistant',
        meta: {
          context_snapshot: {
            source: 'practice',
            question_uid: 'q-1'
          }
        }
      },
      { eventId: '1' }
    )
    store.handleStreamEvent('content.delta', {
      message_id: 'assistant-1',
      index: 0,
      type: 'text',
      text_delta: '先找到'
    })
    store.handleStreamEvent('content.delta', {
      message_id: 'assistant-1',
      index: 0,
      type: 'text',
      text_delta: '前驱结点'
    })
    store.handleStreamEvent('content.delta', {
      message_id: 'assistant-1',
      index: 1,
      type: 'followup_actions',
      actions: [{ action_id: 'copy_answer', label: '复制回答', enabled: true }]
    })
    store.handleStreamEvent(
      'message.end',
      {
        message_id: 'assistant-1',
        stop_reason: 'complete',
        token_usage: { prompt: 3, completion: 4 },
        latency_ms: 12
      },
      { eventId: '4' }
    )

    expect(store.contextSnapshot.value.question_uid).toBe('q-1')
    expect(store.activeMessageId.value).toBe('')
    expect(store.lastEventId.value).toBe('4')
    expect(store.messages.value).toHaveLength(1)
    expect(store.messages.value[0]).toMatchObject({
      id: 'assistant-1',
      role: 'assistant',
      text: '先找到前驱结点',
      status: 'done',
      stopReason: 'complete',
      meta: {
        token_usage: { prompt: 3, completion: 4 },
        latency_ms: 12
      }
    })
    expect(store.messages.value[0].parts).toEqual([
      { type: 'text', text: '先找到前驱结点' },
      {
        type: 'followup_actions',
        actions: [{ action_id: 'copy_answer', label: '复制回答', enabled: true }]
      }
    ])
    expect(store.messages.value[0].parts[0].displayText).toBe('')
    raf.step()
    raf.step(1000)
    expect(store.messages.value[0].parts[0].displayText).toBe('先找到前驱结点')
  })

  it('stores chips deltas on inline messages', () => {
    store.handleStreamEvent('message.start', { message_id: 'assistant-chips', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent('content.delta', {
      message_id: 'assistant-chips',
      index: 0,
      type: 'chips',
      chips: {
        chip_set_id: 'inline_suggestions',
        suggestions: [{ id: 'go', label: '继续', value: '继续讲' }]
      }
    })

    expect(store.messages.value[0].parts).toEqual([
      {
        type: 'chips',
        chip_set_id: 'inline_suggestions',
        suggestions: [{ id: 'go', label: '继续', value: '继续讲', description: '' }]
      }
    ])
  })

  it('keeps error parts on the active assistant message', () => {
    store.handleStreamEvent('message.start', { message_id: 'assistant-2', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent('error', {
      code: 'idle_timeout',
      message: '回复中断',
      retriable: true
    })
    store.handleStreamEvent('message.end', { message_id: 'assistant-2', stop_reason: 'idle_timeout' })

    expect(store.messages.value[0]).toMatchObject({
      id: 'assistant-2',
      status: 'done',
      stopReason: 'idle_timeout'
    })
    expect(store.messages.value[0].parts).toEqual([
      {
        type: 'error',
        code: 'idle_timeout',
        message: '回复中断',
        retriable: true
      }
    ])
  })

  it('records tool call and result events as message parts', () => {
    store.handleStreamEvent('message.start', { message_id: 'assistant-tool', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent(
      'tool.call',
      {
        message_id: 'assistant-tool',
        tool_call_id: 'call-1',
        name: 'get_today_plan',
        arguments: {},
        round: 1
      },
      { eventId: '2' }
    )
    store.handleStreamEvent(
      'tool.result',
      {
        message_id: 'assistant-tool',
        tool_call_id: 'call-1',
        result: { tasks_count: 2 },
        error: null,
        duration_ms: 15
      },
      { eventId: '3' }
    )
    store.handleStreamEvent('content.delta', {
      message_id: 'assistant-tool',
      index: 1,
      type: 'text',
      text: '今天有 2 项计划。'
    })

    expect(store.messages.value[0].parts).toEqual([
      {
        type: 'tool_call',
        tool_call_id: 'call-1',
        name: 'get_today_plan',
        arguments: {},
        round: 1,
        status: 'ok',
        result: { tasks_count: 2 },
        error: null,
        duration_ms: 15
      },
      {
        type: 'text',
        text: '今天有 2 项计划。'
      }
    ])
    expect(store.lastEventId.value).toBe('3')
  })

  it('stores card deltas and applies card.update patches to inline messages', () => {
    store.handleStreamEvent('message.start', { message_id: 'assistant-card', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent(
      'content.delta',
      {
        message_id: 'assistant-card',
        index: 0,
        type: 'card',
        card: {
          card_id: 'concept-card-1',
          card_type: 'concept_explanation_card',
          card_version: '1.0',
          state: 'pending',
          payload: {
            point_id: 'ds.tree.bptree',
            point_name: 'B+ 树',
            explanation_md: ''
          },
          actions: []
        }
      },
      { eventId: '2' }
    )
    store.handleStreamEvent(
      'card.update',
      {
        card_id: 'concept-card-1',
        patch: {
          state: 'active',
          payload: {
            explanation_md: 'B+ 树的叶子结点串成有序链表。',
            alignment: 'aligned',
            in_today_plan: true
          },
          actions: [
            { action_id: 'mark_helpful', label: '有帮助', handler: 'client' },
            { action_id: 'practice_with_concept', label: '刷 3 题巩固', disabled: true }
          ]
        }
      },
      { eventId: '3' }
    )

    expect(store.lastEventId.value).toBe('3')
    expect(store.messages.value[0].cardIds).toEqual(['concept-card-1'])
    expect(store.messages.value[0].parts).toEqual([
      expect.objectContaining({
        type: 'card',
        card_id: 'concept-card-1',
        card_type: 'concept_explanation_card',
        state: 'active',
        payload: expect.objectContaining({
          point_id: 'ds.tree.bptree',
          point_name: 'B+ 树',
          explanation_md: 'B+ 树的叶子结点串成有序链表。',
          alignment: 'aligned',
          in_today_plan: true
        }),
        actions: [
          { action_id: 'mark_helpful', label: '有帮助', handler: 'client' },
          { action_id: 'practice_with_concept', label: '刷 3 题巩固', disabled: true }
        ]
      })
    ])
  })

  it('marks the assistant message cancelled when message.end carries user_cancelled', () => {
    installManualAnimationFrame()
    store.handleStreamEvent('message.start', { message_id: 'assistant-cancel', role: 'assistant' }, { eventId: '1' })
    store.handleStreamEvent('content.delta', {
      message_id: 'assistant-cancel',
      index: 0,
      type: 'text',
      text_delta: '部分回答'
    })
    expect(store.hasInProgressTurn.value).toBe(true)

    store.handleStreamEvent(
      'message.end',
      { message_id: 'assistant-cancel', stop_reason: 'user_cancelled' },
      { eventId: '2' }
    )

    expect(store.messages.value[0].status).toBe('cancelled')
    expect(store.messages.value[0].stopReason).toBe('user_cancelled')
    expect(store.messages.value[0].parts[0].displayText).toBe('部分回答')
    expect(store.activeMessageId.value).toBe('')
    expect(store.hasInProgressTurn.value).toBe(false)
  })

  it('keeps a cancel-requested assistant turn in progress until message.end arrives', () => {
    store.handleStreamEvent('message.start', { message_id: 'assistant-stopping', role: 'assistant' }, { eventId: '1' })

    const message = store.markActiveAssistantCancellationRequested()

    expect(message).toBe(store.messages.value[0])
    expect(store.messages.value[0].status).toBe('cancelling')
    expect(store.messages.value[0].meta.cancel_requested).toBe(true)
    expect(store.hasInProgressTurn.value).toBe(true)

    store.handleStreamEvent(
      'message.end',
      { message_id: 'assistant-stopping', stop_reason: 'user_cancelled' },
      { eventId: '2' }
    )

    expect(store.messages.value[0].status).toBe('cancelled')
    expect(store.hasInProgressTurn.value).toBe(false)
  })
})
