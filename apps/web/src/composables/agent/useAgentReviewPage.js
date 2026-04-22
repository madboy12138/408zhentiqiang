import { computed, watch } from 'vue'
import { useAuth } from '../useAuth'
import { createAgentSseClient } from '../../services/agentSseClient'
import { submitCardActionRequest } from '../../services/cardActionClient'

export function useAgentReviewPage(threadIdRef, agentReviewStore) {
  const auth = useAuth()
  if (!agentReviewStore) {
    throw new Error('useAgentReviewPage requires an agentReviewStore')
  }
  const isLoggedIn = auth.isLoggedIn
  const currentUserKey = computed(() => String(auth.authState.user?.account || auth.authState.user?.id || '').trim())
  const currentThreadId = computed(() => String(threadIdRef?.value || threadIdRef || '').trim())
  const agentSseClient = createAgentSseClient({
    onEvent(eventName, payload, meta) {
      agentReviewStore.handleStreamEvent(eventName, payload, meta)
    },
    onStatus(status, detail) {
      agentReviewStore.setConnectionStatus(status, detail)
    }
  })

  async function connectReviewThread() {
    if (!auth.isLoggedIn.value) return false
    const threadId = currentThreadId.value
    if (!threadId) return false

    agentReviewStore.setActiveUser(auth.authState.user)
    agentReviewStore.setThreadLoading(true)
    agentReviewStore.setThreadError('')

    try {
      if (agentReviewStore.thread.value?.id !== threadId) {
        agentSseClient.disconnect()
        agentReviewStore.resetConversation()
        agentReviewStore.setActiveUser(auth.authState.user)
        agentReviewStore.setThread({
          id: threadId,
          user_id: Number(auth.authState.user?.id || 0),
          kind: 'review',
          parent_thread_id: null,
          title: null
        })
      }

      agentSseClient.connect({
        threadId,
        lastEventId: agentReviewStore.lastEventId.value
      })
      return true
    } catch (error) {
      agentReviewStore.setThreadError(error?.message || '连接复习线程失败，请稍后重试')
      agentReviewStore.setConnectionStatus('error', error?.message || '')
      return false
    } finally {
      agentReviewStore.setThreadLoading(false)
    }
  }

  watch(
    [currentUserKey, currentThreadId],
    ([nextUserKey, nextThreadId], [previousUserKey, previousThreadId] = []) => {
      if (!nextUserKey) {
        agentSseClient.disconnect()
        agentReviewStore.resetForSessionChange()
        return
      }

      if (
        (previousUserKey && previousUserKey !== nextUserKey) ||
        (previousThreadId && previousThreadId !== nextThreadId)
      ) {
        agentSseClient.disconnect()
        agentReviewStore.resetForSessionChange()
      }

      void connectReviewThread()
    },
    { immediate: true }
  )

  function disconnectAgentStream() {
    agentSseClient.disconnect()
  }

  function reconnectAgentStream() {
    void connectReviewThread()
  }

  async function submitCardAction({ cardId, actionId, payload }) {
    const result = await submitCardActionRequest({ cardId, actionId, payload })
    if (currentThreadId.value) {
      agentSseClient.connect({
        threadId: currentThreadId.value,
        lastEventId: agentReviewStore.lastEventId.value
      })
    }
    return result
  }

  return {
    agentReviewStore,
    connectReviewThread,
    currentThreadId,
    disconnectAgentStream,
    isLoggedIn,
    openLoginDialog: auth.openLoginDialog,
    reconnectAgentStream,
    submitCardAction,
    userAccount: auth.userAccount,
    userName: auth.userName
  }
}
