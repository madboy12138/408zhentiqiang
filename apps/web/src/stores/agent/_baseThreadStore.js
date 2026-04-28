import { computed, ref } from 'vue'
import * as typewriter from './_typewriter.js'

const DEFERRED_NOTIFICATION_LIMIT = 20

function setPartDisplayText(part, text) {
  if (!part) return
  Object.defineProperty(part, 'displayText', {
    value: String(text ?? ''),
    writable: true,
    configurable: true,
    enumerable: false
  })
}

function flushMessageTextParts(message) {
  for (const part of message?.parts || []) {
    if (part?.type === 'text') {
      typewriter.flushImmediately(part)
    }
  }
}

export function createThreadState() {
  const thread = ref(null)
  const messages = ref([])
  const contextSnapshot = ref(null)
  const connectionStatus = ref('idle')
  const connectionDetail = ref('')
  const threadLoading = ref(false)
  const threadErrorText = ref('')
  const activeMessageId = ref('')
  const lastEventId = ref('')
  const currentUserId = ref(0)
  const currentUserAccount = ref('')
  const deferredNotifications = ref([])

  const hasInProgressTurn = computed(() => {
    return messages.value.some(
      (message) => message.role === 'assistant' && ['streaming', 'cancelling'].includes(message.status)
    )
  })

  function resetConversation() {
    thread.value = null
    messages.value = []
    contextSnapshot.value = null
    connectionStatus.value = 'idle'
    connectionDetail.value = ''
    threadLoading.value = false
    threadErrorText.value = ''
    activeMessageId.value = ''
    lastEventId.value = ''
    deferredNotifications.value = []
  }

  function recordDeferredNotification(eventName, payload) {
    const entry = {
      kind: eventName === 'card.queued' ? 'queued' : 'deferred',
      event_name: String(eventName || ''),
      payload: payload || {},
      received_at: new Date().toISOString()
    }
    const next = deferredNotifications.value.concat([entry])
    if (next.length > DEFERRED_NOTIFICATION_LIMIT) {
      next.splice(0, next.length - DEFERRED_NOTIFICATION_LIMIT)
    }
    deferredNotifications.value = next
  }

  function resetForSessionChange() {
    resetConversation()
    currentUserId.value = 0
    currentUserAccount.value = ''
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

  function ensureMessage(messageId, role) {
    const normalizedMessageId = String(messageId || '').trim()
    if (!normalizedMessageId) return null

    const existing = messages.value.find((item) => item.id === normalizedMessageId)
    if (existing) {
      if (role) existing.role = role
      return existing
    }

    const message = {
      id: normalizedMessageId,
      role: role || 'assistant',
      text: '',
      parts: [],
      cardIds: [],
      status: 'streaming',
      stopReason: '',
      finishedAt: '',
      meta: {}
    }
    messages.value.push(message)
    return message
  }

  function startMessage(payload = {}, eventId = '') {
    const messageId = String(payload?.message_id || eventId || '').trim()
    if (!messageId) return null

    const role = String(payload?.role || 'assistant')
    if (role !== 'system') {
      activeMessageId.value = messageId
    }
    const message = ensureMessage(messageId, role)
    if (!message) return null

    message.status = role === 'system' ? 'done' : 'streaming'
    message.meta = {
      ...(message.meta || {}),
      ...(payload?.meta && typeof payload.meta === 'object' ? payload.meta : {})
    }
    const snapshot = message.meta?.context_snapshot
    if (snapshot && typeof snapshot === 'object') {
      contextSnapshot.value = snapshot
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
      focus_hint: rawCard.focus_hint === true,
      payload: rawCard.payload && typeof rawCard.payload === 'object' ? rawCard.payload : {},
      actions: Array.isArray(rawCard.actions) ? rawCard.actions : [],
      meta: rawCard.meta && typeof rawCard.meta === 'object' ? rawCard.meta : {},
      origin: rawCard.origin && typeof rawCard.origin === 'object' ? rawCard.origin : null
    }
  }

  function normalizeChipsPart(rawChips = {}) {
    if (!rawChips || typeof rawChips !== 'object') return null
    const suggestions = Array.isArray(rawChips.suggestions) ? rawChips.suggestions : []
    if (!suggestions.length) return null
    return {
      type: 'chips',
      chip_set_id: String(rawChips.chip_set_id || ''),
      suggestions: suggestions.map((chip) => ({
        id: String(chip?.id || ''),
        label: String(chip?.label || ''),
        value: String(chip?.value || ''),
        description: String(chip?.description || '')
      }))
    }
  }

  function appendTextDelta(payload = {}) {
    const messageId = String(payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return

    const hasTextDelta = payload?.text_delta !== undefined && payload?.text_delta !== null
    const deltaText = String(hasTextDelta ? payload.text_delta : payload?.text ?? '')
    if (!deltaText) return

    message.text += deltaText
    const partIndex = resolvePartIndex(payload, message)
    const existingPart = message.parts[partIndex]
    if (existingPart?.type === 'text') {
      existingPart.text += deltaText
      if (!hasTextDelta) {
        setPartDisplayText(existingPart, existingPart.text)
      }
      typewriter.register({ part: existingPart, message })
      return
    }
    const part = {
      type: 'text',
      text: deltaText
    }
    setPartDisplayText(part, hasTextDelta ? '' : deltaText)
    message.parts.splice(partIndex, 0, part)
    typewriter.register({ part: message.parts[partIndex] || part, message })
  }

  function appendFollowupActions(payload = {}) {
    const messageId = String(payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return

    const actions = Array.isArray(payload?.actions) ? payload.actions : []
    const partIndex = resolvePartIndex(payload, message)
    message.parts.splice(partIndex, 0, {
      type: 'followup_actions',
      actions
    })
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

    if (!Array.isArray(message.cardIds)) {
      message.cardIds = []
    }
    if (!message.cardIds.includes(card.card_id)) {
      message.cardIds.push(card.card_id)
    }
  }

  function appendChipsPart(payload = {}) {
    const messageId = String(payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return

    const chips = normalizeChipsPart(payload?.chips || payload)
    if (!chips) return

    const partIndex = resolvePartIndex(payload, message)
    message.parts.splice(partIndex, 0, chips)
  }

  function appendErrorPart(payload = {}) {
    const messageId = String(payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return
    message.parts.push({
      type: 'error',
      code: String(payload?.code || 'error'),
      message: String(payload?.message || '回复中断，请稍后重试'),
      retriable: Boolean(payload?.retriable)
    })
  }

  function appendToolCall(messageId, payload = {}) {
    const normalizedMessageId = String(messageId || payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(normalizedMessageId)
    if (!message) return

    const toolCallId = String(payload?.tool_call_id || '').trim()
    const existingIndex = message.parts.findIndex(
      (part) => part?.type === 'tool_call' && part.tool_call_id === toolCallId
    )
    const nextPart = {
      type: 'tool_call',
      tool_call_id: toolCallId,
      name: String(payload?.name || ''),
      arguments: payload?.arguments && typeof payload.arguments === 'object' ? payload.arguments : {},
      round: Number(payload?.round || 0),
      status: String(payload?.status || 'running')
    }
    if (existingIndex >= 0) {
      message.parts.splice(existingIndex, 1, {
        ...message.parts[existingIndex],
        ...nextPart
      })
      return
    }
    message.parts.push(nextPart)
  }

  function completeToolCall(messageId, toolCallId, payload = {}) {
    const normalizedMessageId = String(messageId || payload?.message_id || activeMessageId.value || '').trim()
    const message = ensureMessage(normalizedMessageId)
    if (!message) return

    const normalizedToolCallId = String(toolCallId || payload?.tool_call_id || '').trim()
    const existingIndex = message.parts.findIndex(
      (part) => part?.type === 'tool_call' && part.tool_call_id === normalizedToolCallId
    )
    const patch = {
      result: payload?.result ?? null,
      error: payload?.error ?? null,
      duration_ms: payload?.duration_ms,
      status: payload?.error ? 'error' : String(payload?.status || 'ok')
    }
    if (existingIndex >= 0) {
      message.parts.splice(existingIndex, 1, {
        ...message.parts[existingIndex],
        ...patch
      })
      return
    }
    message.parts.push({
      type: 'tool_call',
      tool_call_id: normalizedToolCallId,
      name: String(payload?.name || ''),
      arguments: {},
      round: 0,
      ...patch
    })
  }

  function appendMessageDelta(payload = {}) {
    if (payload?.type === 'card') {
      appendCardPart(payload)
      return
    }
    if (payload?.type === 'chips') {
      appendChipsPart(payload)
      return
    }
    if (payload?.type === 'followup_actions') {
      appendFollowupActions(payload)
      return
    }
    if (payload?.type === 'text') {
      appendTextDelta(payload)
    }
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
      if (patch.focus_hint !== undefined) {
        cardPart.focus_hint = patch.focus_hint === true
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
      if (patch.origin !== undefined) {
        cardPart.origin = patch.origin && typeof patch.origin === 'object' ? patch.origin : null
      }
      return
    }
  }

  function finishMessage(payload = {}, eventId = '') {
    const messageId = String(payload?.message_id || activeMessageId.value || eventId || '').trim()
    const message = ensureMessage(messageId)
    if (!message) return

    const stopReason = String(payload?.stop_reason || 'complete')
    message.stopReason = stopReason
    message.status = stopReason === 'user_cancelled' ? 'cancelled' : 'done'
    if (stopReason !== 'complete') {
      flushMessageTextParts(message)
    }
    if (payload?.finished_at !== undefined) {
      message.finishedAt = String(payload.finished_at || '')
    }
    message.meta = {
      ...(message.meta || {}),
      ...(payload?.meta && typeof payload.meta === 'object' ? payload.meta : {}),
      ...(payload?.token_usage ? { token_usage: payload.token_usage } : {}),
      ...(payload?.latency_ms !== undefined ? { latency_ms: payload.latency_ms } : {})
    }

    if (activeMessageId.value === messageId) {
      activeMessageId.value = ''
    }
  }

  function markActiveAssistantCancellationRequested() {
    const messageId = String(activeMessageId.value || '').trim()
    const message = messages.value.find(
      (item) => item.id === messageId && item.role === 'assistant' && item.status === 'streaming'
    )
    if (!message) return null

    message.status = 'cancelling'
    message.meta = {
      ...(message.meta || {}),
      cancel_requested: true
    }
    return message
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

    if (eventName === 'error') {
      appendErrorPart(payload || {})
      return
    }

    if (eventName === 'tool.call') {
      appendToolCall(payload?.message_id, {
        ...(payload || {}),
        status: 'running'
      })
      return
    }

    if (eventName === 'tool.result') {
      completeToolCall(payload?.message_id, payload?.tool_call_id, {
        ...(payload || {}),
        status: payload?.error ? 'error' : 'ok'
      })
      return
    }

    if (eventName === 'card.update') {
      applyCardPatch(payload || {})
      return
    }

    if (eventName === 'card.queued' || eventName === 'card.deferred') {
      recordDeferredNotification(eventName, payload || {})
      return
    }

    if (eventName === 'message.end') {
      finishMessage(payload || {}, meta?.eventId)
    }
  }

  return {
    thread,
    messages,
    contextSnapshot,
    connectionStatus,
    connectionDetail,
    threadLoading,
    threadErrorText,
    activeMessageId,
    lastEventId,
    currentUserId,
    currentUserAccount,
    hasInProgressTurn,
    deferredNotifications,
    resetConversation,
    resetForSessionChange,
    setActiveUser,
    setThread,
    setThreadLoading,
    setThreadError,
    setConnectionStatus,
    appendToolCall,
    completeToolCall,
    markActiveAssistantCancellationRequested,
    handleStreamEvent
  }
}
