import { computed, watch } from 'vue'
import { useAuth } from '../useAuth'
import { createAgentSseClient } from '../../services/agentSseClient'
import { submitCardActionRequest } from '../../services/cardActionClient'
import { useAgentPracticeStore } from '../../stores/useAgentPracticeStore'

export function useAgentPracticePage(threadIdRef) {
  const auth = useAuth()
  const agentPracticeStore = useAgentPracticeStore()
  const isLoggedIn = auth.isLoggedIn
  const currentUserKey = computed(() => String(auth.authState.user?.account || auth.authState.user?.id || '').trim())
  const currentThreadId = computed(() => String(threadIdRef?.value || threadIdRef || '').trim())
  const agentSseClient = createAgentSseClient({
    onEvent(eventName, payload, meta) {
      agentPracticeStore.handleStreamEvent(eventName, payload, meta)
    },
    onStatus(status, detail) {
      agentPracticeStore.setConnectionStatus(status, detail)
    }
  })

  async function connectPracticeThread() {
    if (!auth.isLoggedIn.value) return false
    const threadId = currentThreadId.value
    if (!threadId) return false

    agentPracticeStore.setActiveUser(auth.authState.user)
    agentPracticeStore.setThreadLoading(true)
    agentPracticeStore.setThreadError('')

    try {
      if (agentPracticeStore.thread.value?.id !== threadId) {
        agentSseClient.disconnect()
        agentPracticeStore.resetConversation()
        agentPracticeStore.setActiveUser(auth.authState.user)
        agentPracticeStore.setThread({
          id: threadId,
          user_id: Number(auth.authState.user?.id || 0),
          kind: 'practice',
          parent_thread_id: null,
          title: null
        })
      }

      agentSseClient.connect({
        threadId,
        lastEventId: agentPracticeStore.lastEventId.value
      })
      return true
    } catch (error) {
      agentPracticeStore.setThreadError(error?.message || '连接练习线程失败，请稍后重试')
      agentPracticeStore.setConnectionStatus('error', error?.message || '')
      return false
    } finally {
      agentPracticeStore.setThreadLoading(false)
    }
  }

  watch(
    [currentUserKey, currentThreadId],
    ([nextUserKey, nextThreadId], [previousUserKey, previousThreadId] = []) => {
      if (!nextUserKey) {
        agentSseClient.disconnect()
        agentPracticeStore.resetForSessionChange()
        return
      }

      if (
        (previousUserKey && previousUserKey !== nextUserKey) ||
        (previousThreadId && previousThreadId !== nextThreadId)
      ) {
        agentSseClient.disconnect()
        agentPracticeStore.resetForSessionChange()
      }

      void connectPracticeThread()
    },
    { immediate: true }
  )

  function disconnectAgentStream() {
    agentSseClient.disconnect()
  }

  function reconnectAgentStream() {
    void connectPracticeThread()
  }

  async function submitCardAction({ cardId, actionId, payload }) {
    const result = await submitCardActionRequest({ cardId, actionId, payload })
    if (currentThreadId.value) {
      agentSseClient.connect({
        threadId: currentThreadId.value,
        lastEventId: agentPracticeStore.lastEventId.value
      })
    }
    return result
  }

  return {
    agentPracticeStore,
    connectPracticeThread,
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
