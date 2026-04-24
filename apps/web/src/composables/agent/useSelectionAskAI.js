import { computed, ref, toValue } from 'vue'

import { postSnippetQuestion } from '../../services/agentClient'

export const SNIPPET_SELECTION_MAX_LENGTH = 1200
export const SNIPPET_SURROUNDING_MAX_LENGTH = 2400

function normalizeText(value) {
  return String(value ?? '').replace(/\s+/g, ' ').trim()
}

export function truncateSnippetText(value, maxLength) {
  const text = normalizeText(value)
  if (text.length <= maxLength) return text
  return text.slice(0, maxLength)
}

export function buildSnippetQuestionPayload({
  card,
  threadId,
  selectionText,
  surroundingText = '',
  question = ''
}) {
  const resolvedCard = card || {}
  return {
    ...(threadId ? { thread_id: String(threadId) } : {}),
    card_id: String(resolvedCard.card_id || '').trim(),
    card_type: String(resolvedCard.card_type || '').trim(),
    selection_text: truncateSnippetText(selectionText, SNIPPET_SELECTION_MAX_LENGTH),
    surrounding_text: truncateSnippetText(surroundingText, SNIPPET_SURROUNDING_MAX_LENGTH),
    ...(String(question || '').trim() ? { question: truncateSnippetText(question, 300) } : {})
  }
}

function selectionBelongsToContainer(selection, container) {
  if (!selection || !container || selection.rangeCount === 0) return false
  const range = selection.getRangeAt(0)
  return container.contains(range.commonAncestorContainer)
}

function resolveSelectionPosition(selection, event) {
  if (event?.clientX && event?.clientY) {
    return { x: event.clientX, y: event.clientY }
  }
  try {
    const rect = selection.getRangeAt(0).getBoundingClientRect()
    return { x: rect.left + rect.width / 2, y: rect.bottom }
  } catch {
    return { x: 24, y: 24 }
  }
}

export function useSelectionAskAI(options = {}) {
  const visible = ref(false)
  const asking = ref(false)
  const answerMd = ref('')
  const errorText = ref('')
  const selectionText = ref('')
  const surroundingText = ref('')
  const position = ref({ x: 24, y: 24 })
  const lastPayload = ref(null)

  const enabled = computed(() => Boolean(toValue(options.enabled)))
  const positionStyle = computed(() => ({
    left: `${Math.max(12, Number(position.value.x || 24))}px`,
    top: `${Math.max(12, Number(position.value.y || 24) + 10)}px`
  }))

  function close() {
    visible.value = false
    asking.value = false
    answerMd.value = ''
    errorText.value = ''
    selectionText.value = ''
    surroundingText.value = ''
    lastPayload.value = null
  }

  function captureSelection(event) {
    if (!enabled.value) {
      close()
      return
    }
    const selection = options.getSelection?.() || (typeof window !== 'undefined' ? window.getSelection() : null)
    const container = toValue(options.containerRef)
    if (!selection || selection.isCollapsed || !selectionBelongsToContainer(selection, container)) {
      if (!answerMd.value && !asking.value) close()
      return
    }
    const text = truncateSnippetText(selection.toString(), SNIPPET_SELECTION_MAX_LENGTH)
    if (!text) {
      close()
      return
    }
    selectionText.value = text
    surroundingText.value = truncateSnippetText(container?.innerText || '', SNIPPET_SURROUNDING_MAX_LENGTH)
    position.value = resolveSelectionPosition(selection, event)
    answerMd.value = ''
    errorText.value = ''
    lastPayload.value = null
    visible.value = true
  }

  async function ask(question = '') {
    const card = toValue(options.card) || {}
    const payload = buildSnippetQuestionPayload({
      card,
      threadId: toValue(options.threadId),
      selectionText: selectionText.value,
      surroundingText: surroundingText.value,
      question
    })
    if (!payload.card_id || !payload.card_type || !payload.selection_text) return
    asking.value = true
    answerMd.value = ''
    errorText.value = ''
    lastPayload.value = payload
    try {
      const result = await (options.request || postSnippetQuestion)(payload)
      answerMd.value = String(result?.answer_md || '').trim()
      if (!answerMd.value) {
        errorText.value = 'AI 暂时没有返回可展示的回答'
      }
    } catch (error) {
      errorText.value = error?.message || '划选问 AI 失败，请稍后重试'
    } finally {
      asking.value = false
    }
  }

  async function retry() {
    if (!lastPayload.value) {
      await ask()
      return
    }
    asking.value = true
    answerMd.value = ''
    errorText.value = ''
    try {
      const result = await (options.request || postSnippetQuestion)(lastPayload.value)
      answerMd.value = String(result?.answer_md || '').trim()
      if (!answerMd.value) {
        errorText.value = 'AI 暂时没有返回可展示的回答'
      }
    } catch (error) {
      errorText.value = error?.message || '划选问 AI 失败，请稍后重试'
    } finally {
      asking.value = false
    }
  }

  return {
    answerMd,
    asking,
    captureSelection,
    close,
    errorText,
    positionStyle,
    retry,
    ask,
    selectionText,
    surroundingText,
    visible
  }
}
