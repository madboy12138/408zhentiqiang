import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuth } from '../useAuth'
import { createAgentHomeThread } from '../../services/agentClient'
import { createAgentReviewThread } from '../../services/agentReviewClient'
import { createAgentSseClient } from '../../services/agentSseClient'
import { createAgentPracticeThread } from '../../services/agentPracticeClient'
import { createHomeInlineThread, createInlineIdempotencyKey, postInlineMessage } from '../../services/agentInlineClient'
import { submitCardActionRequest } from '../../services/cardActionClient'
import { useAgentHomeStore } from '../../stores/useAgentHomeStore'

export function useAgentHomePage() {
  const auth = useAuth()
  const router = useRouter()
  const agentHomeStore = useAgentHomeStore()
  const homeComposerSending = ref(false)
  const homeComposerErrorText = ref('')
  const isLoggedIn = auth.isLoggedIn
  const currentUserKey = computed(() => String(auth.authState.user?.account || auth.authState.user?.id || '').trim())
  const currentUserId = computed(() => Number(agentHomeStore.currentUserId.value || 0))
  const currentUserAccount = computed(() => String(auth.authState.user?.account || ''))
  const agentSseClient = createAgentSseClient({
    onEvent(eventName, payload, meta) {
      agentHomeStore.handleStreamEvent(eventName, payload, meta)
    },
    onStatus(status, detail) {
      agentHomeStore.setConnectionStatus(status, detail)
    }
  })

  async function ensureHomeThreadAndConnect() {
    if (!auth.isLoggedIn.value) return false

    const nextUserKey = currentUserKey.value
    if (!nextUserKey) return false

    if (
      agentHomeStore.currentUserAccount.value &&
      agentHomeStore.currentUserAccount.value !== nextUserKey
    ) {
      agentSseClient.disconnect()
      agentHomeStore.resetForSessionChange()
    }

    agentHomeStore.setActiveUser(auth.authState.user)
    agentHomeStore.setThreadLoading(true)
    agentHomeStore.setThreadError('')

    try {
      if (!agentHomeStore.thread.value) {
        const thread = await createAgentHomeThread()
        agentHomeStore.setThread(thread)
      }

      if (agentHomeStore.thread.value?.id) {
        agentSseClient.connect({
          threadId: agentHomeStore.thread.value.id,
          lastEventId: agentHomeStore.lastEventId.value
        })
      }

      return true
    } catch (error) {
      agentHomeStore.setThreadError(error?.message || '启动工作台失败，请稍后重试')
      agentHomeStore.setConnectionStatus('error', error?.message || '')
      return false
    } finally {
      agentHomeStore.setThreadLoading(false)
    }
  }

  watch(
    currentUserKey,
    (nextUserKey, previousUserKey) => {
      if (!nextUserKey) {
        agentSseClient.disconnect()
        agentHomeStore.resetForSessionChange()
        return
      }

      if (previousUserKey && previousUserKey !== nextUserKey) {
        agentSseClient.disconnect()
        agentHomeStore.resetForSessionChange()
      }

      void ensureHomeThreadAndConnect()
    },
    { immediate: true }
  )

  function disconnectAgentStream() {
    agentSseClient.disconnect()
  }

  function reconnectAgentStream() {
    void ensureHomeThreadAndConnect()
  }

  async function submitCardAction({ cardId, actionId, payload }) {
    const result = await submitCardActionRequest({ cardId, actionId, payload })
    const nextThreadId = String(
      result?.thread_id ||
        result?.result?.thread_id ||
        result?.response_result?.thread_id ||
        ''
    ).trim()

    if (actionId === 'start_review' && nextThreadId) {
      await router.push({
        name: 'agent-review',
        params: {
          threadId: nextThreadId
        }
      })
      return result
    }

    if (actionId === 'ask_agent' && nextThreadId) {
      await router.push({
        name: 'agent-inline',
        params: {
          threadId: nextThreadId
        }
      })
      return result
    }

    if (agentHomeStore.thread.value?.id) {
      agentSseClient.connect({
        threadId: agentHomeStore.thread.value.id,
        lastEventId: agentHomeStore.lastEventId.value
      })
    }
    return result
  }

  async function sendHomeComposerText(text) {
    const content = String(text || '').trim()
    if (!content || homeComposerSending.value) return null
    if (!isLoggedIn.value) {
      auth.openLoginDialog()
      return null
    }

    const parentThreadId = String(agentHomeStore.thread.value?.id || '').trim()
    if (!parentThreadId) {
      homeComposerErrorText.value = '工作台会话未就绪'
      throw new Error(homeComposerErrorText.value)
    }

    homeComposerSending.value = true
    homeComposerErrorText.value = ''
    try {
      const inlineThread = await createHomeInlineThread({ parentThreadId })
      const inlineThreadId = String(inlineThread?.id || '').trim()
      if (!inlineThreadId) {
        throw new Error('Agent 对话响应格式异常')
      }

      await postInlineMessage({
        threadId: inlineThreadId,
        text: content,
        idempotencyKey: createInlineIdempotencyKey()
      })
      await router.push({
        name: 'agent-inline',
        params: {
          threadId: inlineThreadId
        }
      })
      return inlineThread
    } catch (error) {
      homeComposerErrorText.value = error?.message || '发送问题失败，请稍后重试'
      throw error
    } finally {
      homeComposerSending.value = false
    }
  }

  async function startPracticeTask(task) {
    const planTaskId = String(task?.id || '').trim()
    const parentThreadId = String(agentHomeStore.thread.value?.id || '').trim()
    if (!planTaskId || !parentThreadId) {
      throw new Error('练习入口缺少计划任务')
    }

    const practiceThread = await createAgentPracticeThread({
      parentThreadId,
      planTaskId
    })
    if (!practiceThread?.id) {
      throw new Error('练习线程响应格式异常')
    }
    await router.push({
      name: 'agent-practice',
      params: {
        threadId: practiceThread.id
      }
    })
    return practiceThread
  }

  async function startReviewTask(task) {
    const planTaskId = String(task?.id || '').trim()
    const parentThreadId = String(agentHomeStore.thread.value?.id || '').trim()
    if (!planTaskId || !parentThreadId) {
      throw new Error('复习入口缺少计划任务')
    }

    const reviewThread = await createAgentReviewThread({
      parentThreadId,
      planTaskId
    })
    if (!reviewThread?.id) {
      throw new Error('复习线程响应格式异常')
    }
    await router.push({
      name: 'agent-review',
      params: {
        threadId: reviewThread.id
      }
    })
    return reviewThread
  }

  return {
    agentHomeStore,
    currentUserAccount,
    currentUserId,
    disconnectAgentStream,
    ensureHomeThreadAndConnect,
    homeComposerErrorText,
    homeComposerSending,
    isLoggedIn,
    openLoginDialog: auth.openLoginDialog,
    reconnectAgentStream,
    sendHomeComposerText,
    startReviewTask,
    startPracticeTask,
    submitCardAction,
    userAccount: auth.userAccount,
    userName: auth.userName
  }
}
