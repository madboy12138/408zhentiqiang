import { computed, ref, watch } from 'vue'
import { useAuth } from '../useAuth'
import { createAgentSseClient } from '../../services/agentSseClient'
import { createInlineIdempotencyKey, postInlineMessage } from '../../services/agentInlineClient'
import { useAgentInlineStore } from '../../stores/useAgentInlineStore'

export function useAgentInlinePage(threadIdRef) {
  const auth = useAuth()
  const agentInlineStore = useAgentInlineStore()
  const sending = ref(false)
  const sendErrorText = ref('')
  const isLoggedIn = auth.isLoggedIn
  const currentUserKey = computed(() => String(auth.authState.user?.account || auth.authState.user?.id || '').trim())
  const currentThreadId = computed(() => String(threadIdRef?.value || threadIdRef || '').trim())
  const agentSseClient = createAgentSseClient({
    onEvent(eventName, payload, meta) {
      agentInlineStore.handleStreamEvent(eventName, payload, meta)
    },
    onStatus(status, detail) {
      agentInlineStore.setConnectionStatus(status, detail)
    }
  })

  async function connectInlineThread() {
    if (!auth.isLoggedIn.value) return false
    const threadId = currentThreadId.value
    if (!threadId) return false

    agentInlineStore.setActiveUser(auth.authState.user)
    agentInlineStore.setThreadLoading(true)
    agentInlineStore.setThreadError('')

    try {
      if (agentInlineStore.thread.value?.id !== threadId) {
        agentSseClient.disconnect()
        agentInlineStore.resetConversation()
        agentInlineStore.setActiveUser(auth.authState.user)
        agentInlineStore.setThread({
          id: threadId,
          user_id: Number(auth.authState.user?.id || 0),
          kind: 'inline',
          parent_thread_id: null,
          title: null
        })
      }

      agentSseClient.connect({
        threadId,
        lastEventId: agentInlineStore.lastEventId.value
      })
      return true
    } catch (error) {
      agentInlineStore.setThreadError(error?.message || '连接追问会话失败，请稍后重试')
      agentInlineStore.setConnectionStatus('error', error?.message || '')
      return false
    } finally {
      agentInlineStore.setThreadLoading(false)
    }
  }

  watch(
    [currentUserKey, currentThreadId],
    ([nextUserKey, nextThreadId], [previousUserKey, previousThreadId] = []) => {
      if (!nextUserKey) {
        agentSseClient.disconnect()
        agentInlineStore.resetForSessionChange()
        return
      }

      if (
        (previousUserKey && previousUserKey !== nextUserKey) ||
        (previousThreadId && previousThreadId !== nextThreadId)
      ) {
        agentSseClient.disconnect()
        agentInlineStore.resetForSessionChange()
      }

      void connectInlineThread()
    },
    { immediate: true }
  )

  function disconnectAgentStream() {
    agentSseClient.disconnect()
  }

  function reconnectAgentStream() {
    void connectInlineThread()
  }

  async function sendInlineText(text) {
    const content = String(text || '').trim()
    if (!content || sending.value || agentInlineStore.hasInProgressTurn.value) return null
    sending.value = true
    sendErrorText.value = ''
    try {
      return await postInlineMessage({
        threadId: currentThreadId.value,
        text: content,
        idempotencyKey: createInlineIdempotencyKey()
      })
    } catch (error) {
      sendErrorText.value = error?.message || '发送消息失败，请稍后重试'
      throw error
    } finally {
      sending.value = false
    }
  }

  return {
    agentInlineStore,
    connectInlineThread,
    currentThreadId,
    disconnectAgentStream,
    isLoggedIn,
    openLoginDialog: auth.openLoginDialog,
    reconnectAgentStream,
    sendErrorText,
    sendInlineText,
    sending,
    userAccount: auth.userAccount,
    userName: auth.userName
  }
}
