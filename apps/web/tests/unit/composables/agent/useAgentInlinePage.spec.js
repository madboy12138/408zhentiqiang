import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, ref } from 'vue'

const inlineStoreState = vi.hoisted(() => ({
  current: null
}))
const inlineClientState = vi.hoisted(() => ({
  cancelInlineTurn: vi.fn(),
  createInlineIdempotencyKey: vi.fn(() => 'inline-key-1'),
  postInlineMessage: vi.fn()
}))
const sseClientState = vi.hoisted(() => ({
  connect: vi.fn(),
  disconnect: vi.fn()
}))

vi.mock('../../../../src/composables/useAuth.js', () => ({
  useAuth: () => ({
    authState: {
      user: {
        id: 42,
        account: 'inline-user',
        name: 'Inline User'
      }
    },
    isLoggedIn: ref(true),
    openLoginDialog: vi.fn(),
    userAccount: ref('inline-user'),
    userName: ref('Inline User')
  })
}))

vi.mock('../../../../src/services/agentSseClient.js', () => ({
  createAgentSseClient: () => sseClientState
}))

vi.mock('../../../../src/services/agentInlineClient.js', () => ({
  cancelInlineTurn: inlineClientState.cancelInlineTurn,
  createInlineIdempotencyKey: inlineClientState.createInlineIdempotencyKey,
  postInlineMessage: inlineClientState.postInlineMessage
}))

vi.mock('../../../../src/stores/useAgentInlineStore.js', () => ({
  useAgentInlineStore: () => inlineStoreState.current
}))

async function mountComposable(factory) {
  let exposed
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp({
    setup() {
      exposed = factory()
      return () => null
    }
  })
  app.mount(host)
  await nextTick()
  await Promise.resolve()
  return {
    exposed,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

function createInlineStore({ hasInProgressTurn = true } = {}) {
  return {
    thread: ref({
      id: 'inline-thread-1',
      kind: 'inline'
    }),
    messages: ref([]),
    contextSnapshot: ref(null),
    connectionStatus: ref('idle'),
    connectionDetail: ref(''),
    threadLoading: ref(false),
    threadErrorText: ref(''),
    activeMessageId: ref('assistant-1'),
    lastEventId: ref(''),
    currentUserId: ref(42),
    currentUserAccount: ref('inline-user'),
    hasInProgressTurn: ref(hasInProgressTurn),
    resetConversation: vi.fn(),
    resetForSessionChange: vi.fn(),
    setActiveUser: vi.fn(),
    setThread: vi.fn(),
    setThreadLoading: vi.fn(),
    setThreadError: vi.fn(),
    setConnectionStatus: vi.fn(),
    handleStreamEvent: vi.fn(),
    markActiveAssistantCancellationRequested: vi.fn()
  }
}

describe('useAgentInlinePage stop turn', () => {
  beforeEach(() => {
    vi.resetModules()
    inlineClientState.cancelInlineTurn.mockReset()
    inlineClientState.createInlineIdempotencyKey.mockClear()
    inlineClientState.postInlineMessage.mockReset()
    sseClientState.connect.mockReset()
    sseClientState.disconnect.mockReset()
    inlineStoreState.current = createInlineStore()
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('requests cancellation and marks the active assistant message as stopping', async () => {
    inlineClientState.cancelInlineTurn.mockResolvedValue({
      thread_id: 'inline-thread-1',
      cancelled: true
    })

    const { useAgentInlinePage } = await import('../../../../src/composables/agent/useAgentInlinePage.js')
    const mounted = await mountComposable(() => useAgentInlinePage(ref('inline-thread-1')))

    const result = await mounted.exposed.stopInlineTurn()

    expect(inlineClientState.cancelInlineTurn).toHaveBeenCalledWith({
      threadId: 'inline-thread-1'
    })
    expect(inlineStoreState.current.markActiveAssistantCancellationRequested).toHaveBeenCalledTimes(1)
    expect(result).toEqual({
      thread_id: 'inline-thread-1',
      cancelled: true
    })

    mounted.unmount()
  })

  it('does not call cancel when no assistant turn is in progress', async () => {
    inlineStoreState.current = createInlineStore({ hasInProgressTurn: false })

    const { useAgentInlinePage } = await import('../../../../src/composables/agent/useAgentInlinePage.js')
    const mounted = await mountComposable(() => useAgentInlinePage(ref('inline-thread-1')))

    const result = await mounted.exposed.stopInlineTurn()

    expect(result).toBeNull()
    expect(inlineClientState.cancelInlineTurn).not.toHaveBeenCalled()
    expect(inlineStoreState.current.markActiveAssistantCancellationRequested).not.toHaveBeenCalled()

    mounted.unmount()
  })

  it('surfaces non-benign cancellation errors', async () => {
    inlineClientState.cancelInlineTurn.mockRejectedValue(
      Object.assign(new Error('停止回复失败'), {
        detail: {
          code: 'server_error'
        }
      })
    )

    const { useAgentInlinePage } = await import('../../../../src/composables/agent/useAgentInlinePage.js')
    const mounted = await mountComposable(() => useAgentInlinePage(ref('inline-thread-1')))

    await mounted.exposed.stopInlineTurn()

    expect(mounted.exposed.cancelErrorText.value).toBe('停止回复失败')
    expect(inlineStoreState.current.markActiveAssistantCancellationRequested).not.toHaveBeenCalled()

    mounted.unmount()
  })

  it('resets local send and cancel status for embedded inline panels', async () => {
    inlineStoreState.current = createInlineStore({ hasInProgressTurn: false })
    inlineClientState.postInlineMessage.mockRejectedValue(new Error('发送失败'))
    inlineClientState.cancelInlineTurn.mockRejectedValue(
      Object.assign(new Error('停止回复失败'), {
        detail: {
          code: 'server_error'
        }
      })
    )

    const { useAgentInlinePage } = await import('../../../../src/composables/agent/useAgentInlinePage.js')
    const mounted = await mountComposable(() => useAgentInlinePage(ref('inline-thread-1')))

    await expect(mounted.exposed.sendInlineText('继续问')).rejects.toThrow('发送失败')
    inlineStoreState.current.hasInProgressTurn.value = true
    await mounted.exposed.stopInlineTurn()

    expect(mounted.exposed.sendErrorText.value).toBe('发送失败')
    expect(mounted.exposed.cancelErrorText.value).toBe('停止回复失败')

    mounted.exposed.resetInlineLocalState()

    expect(mounted.exposed.sending.value).toBe(false)
    expect(mounted.exposed.cancelling.value).toBe(false)
    expect(mounted.exposed.sendErrorText.value).toBe('')
    expect(mounted.exposed.cancelErrorText.value).toBe('')

    mounted.unmount()
  })
})
