import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, ref } from 'vue'

const routerPushMock = vi.hoisted(() => vi.fn())
const homeThreadState = vi.hoisted(() => ({
  current: null
}))
const agentClientState = vi.hoisted(() => ({
  createAgentHomeThread: vi.fn(),
  createAgentReviewThread: vi.fn(),
  createAgentPracticeThread: vi.fn(),
  submitCardActionRequest: vi.fn()
}))
const inlineClientState = vi.hoisted(() => ({
  createHomeInlineThread: vi.fn(),
  createInlineIdempotencyKey: vi.fn(() => 'home-inline-key-1'),
  postInlineMessage: vi.fn()
}))
const sseClientState = vi.hoisted(() => ({
  connect: vi.fn(),
  disconnect: vi.fn()
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: routerPushMock
  })
}))

vi.mock('../../../../src/composables/useAuth.js', () => ({
  useAuth: () => ({
    authState: {
      user: {
        id: 42,
        account: 'review-user'
      }
    },
    isLoggedIn: ref(true),
    openLoginDialog: vi.fn(),
    userAccount: ref('review-user'),
    userName: ref('Review User')
  })
}))

vi.mock('../../../../src/services/agentClient.js', () => ({
  createAgentHomeThread: agentClientState.createAgentHomeThread
}))

vi.mock('../../../../src/services/agentReviewClient.js', () => ({
  createAgentReviewThread: agentClientState.createAgentReviewThread
}))

vi.mock('../../../../src/services/agentPracticeClient.js', () => ({
  createAgentPracticeThread: agentClientState.createAgentPracticeThread
}))

vi.mock('../../../../src/services/agentInlineClient.js', () => ({
  createHomeInlineThread: inlineClientState.createHomeInlineThread,
  createInlineIdempotencyKey: inlineClientState.createInlineIdempotencyKey,
  postInlineMessage: inlineClientState.postInlineMessage
}))

vi.mock('../../../../src/services/agentSseClient.js', () => ({
  createAgentSseClient: () => sseClientState
}))

vi.mock('../../../../src/services/cardActionClient.js', () => ({
  submitCardActionRequest: agentClientState.submitCardActionRequest
}))

vi.mock('../../../../src/stores/useAgentHomeStore.js', () => ({
  useAgentHomeStore: () => homeThreadState.current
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

describe('useAgentHomePage review entry', () => {
  beforeEach(() => {
    routerPushMock.mockReset()
    sseClientState.connect.mockReset()
    sseClientState.disconnect.mockReset()
    agentClientState.createAgentHomeThread.mockReset()
    agentClientState.createAgentReviewThread.mockReset()
    agentClientState.createAgentPracticeThread.mockReset()
    agentClientState.submitCardActionRequest.mockReset()
    inlineClientState.createHomeInlineThread.mockReset()
    inlineClientState.createInlineIdempotencyKey.mockClear()
    inlineClientState.postInlineMessage.mockReset()
    homeThreadState.current = {
      thread: ref({
        id: 'home-thread-1',
        kind: 'home'
      }),
      messages: ref([]),
      connectionStatus: ref('idle'),
      connectionDetail: ref(''),
      threadLoading: ref(false),
      threadErrorText: ref(''),
      activeMessageId: ref(''),
      lastEventId: ref(''),
      currentUserId: ref(42),
      currentUserAccount: ref('review-user'),
      resetConversation: vi.fn(),
      resetForSessionChange: vi.fn(),
      setActiveUser: vi.fn(),
      setThread: vi.fn(),
      setThreadLoading: vi.fn(),
      setThreadError: vi.fn(),
      setConnectionStatus: vi.fn(),
      handleStreamEvent: vi.fn()
    }
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('creates a review thread from a plan task and navigates to the review page', async () => {
    agentClientState.createAgentReviewThread.mockResolvedValue({
      id: 'review-thread-1',
      user_id: 42,
      kind: 'review',
      parent_thread_id: 'home-thread-1'
    })

    const { useAgentHomePage } = await import('../../../../src/composables/agent/useAgentHomePage.js')
    const mounted = await mountComposable(() => useAgentHomePage())

    await mounted.exposed.startReviewTask({
      id: 'task-review-1'
    })

    expect(agentClientState.createAgentReviewThread).toHaveBeenCalledWith({
      parentThreadId: 'home-thread-1',
      planTaskId: 'task-review-1'
    })
    expect(routerPushMock).toHaveBeenCalledWith({
      name: 'agent-review',
      params: {
        threadId: 'review-thread-1'
      }
    })

    mounted.unmount()
  })

  it('routes start_review card actions to the review page when the backend returns a thread id', async () => {
    agentClientState.submitCardActionRequest.mockResolvedValue({
      result: {
        thread_id: 'review-thread-2'
      }
    })

    const { useAgentHomePage } = await import('../../../../src/composables/agent/useAgentHomePage.js')
    const mounted = await mountComposable(() => useAgentHomePage())

    await mounted.exposed.submitCardAction({
      cardId: 'wrong-book-card',
      actionId: 'start_review',
      payload: {}
    })

    expect(agentClientState.submitCardActionRequest).toHaveBeenCalledWith({
      cardId: 'wrong-book-card',
      actionId: 'start_review',
      payload: {}
    })
    expect(routerPushMock).toHaveBeenCalledWith({
      name: 'agent-review',
      params: {
        threadId: 'review-thread-2'
      }
    })

    mounted.unmount()
  })

  it('keeps ask_agent card actions on the home page when the backend returns a thread id', async () => {
    agentClientState.submitCardActionRequest.mockResolvedValue({
      result: {
        thread_id: 'inline-thread-1'
      }
    })

    const { useAgentHomePage } = await import('../../../../src/composables/agent/useAgentHomePage.js')
    const mounted = await mountComposable(() => useAgentHomePage())

    const result = await mounted.exposed.submitCardAction({
      cardId: 'home-ask-card',
      actionId: 'ask_agent',
      payload: {}
    })

    expect(result).toEqual({
      result: {
        thread_id: 'inline-thread-1'
      }
    })
    expect(routerPushMock).not.toHaveBeenCalled()

    mounted.unmount()
  })

  it('sends sticky composer text through the home-origin inline thread without navigating', async () => {
    inlineClientState.createHomeInlineThread.mockResolvedValue({
      id: 'inline-thread-composer',
      user_id: 42,
      kind: 'inline',
      parent_thread_id: 'home-thread-1'
    })
    inlineClientState.postInlineMessage.mockResolvedValue({
      message_id: 'user-message-1',
      thread_id: 'inline-thread-composer'
    })

    const { useAgentHomePage } = await import('../../../../src/composables/agent/useAgentHomePage.js')
    const mounted = await mountComposable(() => useAgentHomePage())

    const result = await mounted.exposed.sendHomeComposerText('  讲讲 B+ 树  ')

    expect(result).toMatchObject({
      id: 'inline-thread-composer',
      parent_thread_id: 'home-thread-1'
    })
    expect(inlineClientState.createHomeInlineThread).toHaveBeenCalledWith({
      parentThreadId: 'home-thread-1'
    })
    expect(inlineClientState.postInlineMessage).toHaveBeenCalledWith({
      threadId: 'inline-thread-composer',
      text: '讲讲 B+ 树',
      idempotencyKey: 'home-inline-key-1'
    })
    expect(routerPushMock).not.toHaveBeenCalled()
    expect(mounted.exposed.homeComposerErrorText.value).toBe('')

    mounted.unmount()
  })

  it('does not navigate for other home card actions without a returned thread id', async () => {
    agentClientState.submitCardActionRequest.mockResolvedValue({
      result: {
        status: 'saved'
      }
    })

    const { useAgentHomePage } = await import('../../../../src/composables/agent/useAgentHomePage.js')
    const mounted = await mountComposable(() => useAgentHomePage())

    await mounted.exposed.submitCardAction({
      cardId: 'retrospective-card',
      actionId: 'add_reflection',
      payload: { text: '复盘' }
    })

    expect(routerPushMock).not.toHaveBeenCalled()
    expect(sseClientState.connect).toHaveBeenCalledWith({
      threadId: 'home-thread-1',
      lastEventId: ''
    })

    mounted.unmount()
  })
})
