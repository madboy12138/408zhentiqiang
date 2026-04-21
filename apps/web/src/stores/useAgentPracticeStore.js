import { ref } from 'vue'

let agentPracticeStore = null

function createAgentPracticeStore() {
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
      parts: [],
      cardIds: [],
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

  function resolvePartIndex(payload, message) {
    const index = Number(payload?.index)
    if (Number.isInteger(index) && index >= 0) {
      return index
    }
    return message.parts.length
  }

  function normalizeCardPart(rawCard = {}) {
    if (!rawCard || typeof rawCard !== 'object') return null
    const cardId = String(rawCard.card_id || '').trim()
    if (!cardId) return null
    return {
      type: 'card',
      card_id: cardId,
      card_type: String(rawCard.card_type || ''),
      card_version: String(rawCard.card_version || ''),
      state: String(rawCard.state || 'active'),
      payload: rawCard.payload && typeof rawCard.payload === 'object' ? rawCard.payload : {},
      actions: Array.isArray(rawCard.actions) ? rawCard.actions : [],
      meta: rawCard.meta && typeof rawCard.meta === 'object' ? rawCard.meta : {}
    }
  }

  function appendTextPart(payload = {}) {
    const messageId = String(payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return

    const deltaText = String(payload?.text || '')
    if (deltaText) {
      message.text += deltaText
      const partIndex = resolvePartIndex(payload, message)
      const existingPart = message.parts[partIndex]
      if (existingPart?.type === 'text') {
        existingPart.text += deltaText
      } else {
        message.parts.splice(partIndex, 0, {
          type: 'text',
          text: deltaText
        })
      }
    }
  }

  function appendCardPart(payload = {}) {
    const messageId = String(payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return

    const card = normalizeCardPart(payload?.card || payload)
    if (!card) return

    const existingIndex = message.parts.findIndex((part) => part?.type === 'card' && part.card_id === card.card_id)
    if (existingIndex >= 0) {
      message.parts.splice(existingIndex, 1, card)
    } else {
      const partIndex = resolvePartIndex(payload, message)
      message.parts.splice(partIndex, 0, card)
    }

    if (!message.cardIds.includes(card.card_id)) {
      message.cardIds.push(card.card_id)
    }
  }

  function appendMessageDelta(payload = {}) {
    if (payload?.type === 'card') {
      appendCardPart(payload)
      return
    }
    appendTextPart(payload)
  }

  function applyCardPatch(payload = {}) {
    const cardId = String(payload?.card_id || '').trim()
    const patch = payload?.patch && typeof payload.patch === 'object' ? payload.patch : {}
    if (!cardId) return

    for (const message of messages.value) {
      if (Array.isArray(message.cardIds) && !message.cardIds.includes(cardId)) {
        continue
      }

      const cardPart = message.parts?.find((part) => part?.type === 'card' && part.card_id === cardId)
      if (!cardPart) continue

      if (patch.state !== undefined) {
        cardPart.state = String(patch.state || '')
      }
      if (patch.payload && typeof patch.payload === 'object') {
        cardPart.payload = {
          ...(cardPart.payload || {}),
          ...patch.payload
        }
      }
      if (patch.actions !== undefined) {
        cardPart.actions = Array.isArray(patch.actions) ? patch.actions : []
      }
      if (patch.meta && typeof patch.meta === 'object') {
        cardPart.meta = {
          ...(cardPart.meta || {}),
          ...patch.meta
        }
      }
      return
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
      return
    }

    if (eventName === 'card.update') {
      applyCardPatch(payload || {})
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

export function useAgentPracticeStore() {
  if (!agentPracticeStore) {
    agentPracticeStore = createAgentPracticeStore()
  }

  return agentPracticeStore
}
