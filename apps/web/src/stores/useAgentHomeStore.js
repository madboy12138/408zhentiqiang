import { ref } from 'vue'

let agentHomeStore = null

function createAgentHomeStore() {
  const thread = ref(null)
  const messages = ref([])
  const connectionStatus = ref('idle')
  const connectionDetail = ref('')
  const threadLoading = ref(false)
  const threadErrorText = ref('')
  const activeMessageId = ref('')
  const lastEventId = ref('')
  const currentUserId = ref(0)
  const currentUserAccount = ref('')

  function resetConversation() {
    thread.value = null
    messages.value = []
    connectionStatus.value = 'idle'
    connectionDetail.value = ''
    threadLoading.value = false
    threadErrorText.value = ''
    activeMessageId.value = ''
    lastEventId.value = ''
  }

  function setActiveUser(user) {
    const rawUserId = String(user?.id || '').trim()
    const numericUserId = Number(rawUserId)
    const prefixedUserId = rawUserId.match(/^u-(\d+)$/)?.[1]
    currentUserId.value = Number.isFinite(numericUserId) ? numericUserId : Number(prefixedUserId || 0)
    currentUserAccount.value = String(user?.account || '')
  }

  function setThread(nextThread) {
    thread.value = nextThread || null
    if (nextThread?.user_id) {
      currentUserId.value = Number(nextThread.user_id || 0)
    }
    threadErrorText.value = ''
  }

  function setThreadLoading(nextLoading) {
    threadLoading.value = Boolean(nextLoading)
  }

  function setThreadError(message) {
    threadErrorText.value = String(message || '')
  }

  function setConnectionStatus(status, detail = '') {
    connectionStatus.value = String(status || 'idle')
    connectionDetail.value = String(detail || '')
  }

  function recordLastEventId(eventId) {
    const normalizedEventId = String(eventId || '').trim()
    if (normalizedEventId) {
      lastEventId.value = normalizedEventId
    }
  }

  function ensureMessage(messageId) {
    const normalizedMessageId = String(messageId || '').trim()
    if (!normalizedMessageId) return null

    const existing = messages.value.find((item) => item.id === normalizedMessageId)
    if (existing) {
      return existing
    }

    const message = {
      id: normalizedMessageId,
      role: 'assistant',
      text: '',
      status: 'streaming',
      createdAt: '',
      finishedAt: '',
      meta: {}
    }
    messages.value.push(message)
    return message
  }

  function startMessage(payload = {}, eventId = '') {
    const messageId = String(payload?.message_id || eventId || '').trim()
    if (!messageId) return null

    activeMessageId.value = messageId
    const message = ensureMessage(messageId)
    if (message) {
      message.status = 'streaming'
      message.meta = {
        ...(message.meta || {}),
        ...(payload?.meta && typeof payload.meta === 'object' ? payload.meta : {})
      }
    }
    return message
  }

  function appendMessageDelta(payload = {}) {
    const messageId = String(payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return

    const deltaText = String(payload?.text || '')
    if (deltaText) {
      message.text += deltaText
    }
  }

  function finishMessage(payload = {}, eventId = '') {
    const messageId = String(payload?.message_id || activeMessageId.value || eventId || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return

    message.status = 'done'
    message.finishedAt = String(payload?.finished_at || '')
    message.meta = {
      ...(message.meta || {}),
      ...(payload?.meta && typeof payload.meta === 'object' ? payload.meta : {})
    }

    if (activeMessageId.value === messageId) {
      activeMessageId.value = ''
    }
  }

  function handleStreamEvent(eventName, payload, meta = {}) {
    recordLastEventId(meta?.eventId)

    if (eventName === 'message.start') {
      startMessage(payload || {}, meta?.eventId)
      return
    }

    if (eventName === 'content.delta') {
      appendMessageDelta(payload || {})
      return
    }

    if (eventName === 'message.end') {
      finishMessage(payload || {}, meta?.eventId)
    }
  }

  function resetForSessionChange() {
    resetConversation()
    setActiveUser(null)
  }

  return {
    thread,
    messages,
    connectionStatus,
    connectionDetail,
    threadLoading,
    threadErrorText,
    activeMessageId,
    lastEventId,
    currentUserId,
    currentUserAccount,
    resetConversation,
    resetForSessionChange,
    setActiveUser,
    setThread,
    setThreadLoading,
    setThreadError,
    setConnectionStatus,
    handleStreamEvent
  }
}

export function useAgentHomeStore() {
  if (!agentHomeStore) {
    agentHomeStore = createAgentHomeStore()
  }

  return agentHomeStore
}
