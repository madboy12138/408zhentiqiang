import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

const MIN_SELECTION_LENGTH = 2
const MAX_SELECTION_LENGTH = 600

function nodeWithin(node, container) {
  if (!container) return false
  let cursor = node
  while (cursor) {
    if (cursor === container) return true
    cursor = cursor.parentNode
  }
  return false
}

export function useAnalysisSelectionBubble(containerRef, { enabled } = {}) {
  const bubble = reactive({
    visible: false,
    text: '',
    x: 0,
    y: 0
  })

  const enabledRef = ref(true)
  if (enabled && typeof enabled === 'object' && 'value' in enabled) {
    watch(
      () => enabled.value,
      (value) => {
        enabledRef.value = Boolean(value)
        if (!value) hide()
      },
      { immediate: true }
    )
  }

  function hide() {
    bubble.visible = false
    bubble.text = ''
  }

  function positionFromRange(range) {
    const rect = range.getBoundingClientRect()
    if (!rect || (rect.width === 0 && rect.height === 0)) return null
    // 水平居中在选区中央，再往上 8px 留给气泡本身。
    return {
      x: Math.round(rect.left + rect.width / 2),
      y: Math.round(rect.top - 8)
    }
  }

  function handleSelectionChange() {
    if (!enabledRef.value) return
    const container = containerRef.value
    if (!container) {
      hide()
      return
    }

    const selection = window.getSelection?.()
    if (!selection || selection.rangeCount === 0 || selection.isCollapsed) {
      hide()
      return
    }

    const range = selection.getRangeAt(0)
    if (!nodeWithin(range.startContainer, container) || !nodeWithin(range.endContainer, container)) {
      hide()
      return
    }

    const text = String(selection.toString() || '').trim()
    if (text.length < MIN_SELECTION_LENGTH) {
      hide()
      return
    }

    const truncated = text.length > MAX_SELECTION_LENGTH ? `${text.slice(0, MAX_SELECTION_LENGTH)}…` : text
    const pos = positionFromRange(range)
    if (!pos) {
      hide()
      return
    }

    bubble.text = truncated
    bubble.x = pos.x
    bubble.y = pos.y
    bubble.visible = true
  }

  function handleGlobalMouseDown(event) {
    if (!bubble.visible) return
    // 点击气泡自身时保留选区和气泡；点其他区域才消。
    const bubbleEl = document.querySelector('[data-selection-bubble]')
    if (bubbleEl && bubbleEl.contains(event.target)) return
    hide()
  }

  function handleScrollOrResize() {
    if (bubble.visible) hide()
  }

  function bind() {
    document.addEventListener('selectionchange', handleSelectionChange)
    document.addEventListener('mousedown', handleGlobalMouseDown)
    window.addEventListener('scroll', handleScrollOrResize, true)
    window.addEventListener('resize', handleScrollOrResize)
  }

  function unbind() {
    document.removeEventListener('selectionchange', handleSelectionChange)
    document.removeEventListener('mousedown', handleGlobalMouseDown)
    window.removeEventListener('scroll', handleScrollOrResize, true)
    window.removeEventListener('resize', handleScrollOrResize)
  }

  onMounted(() => {
    bind()
  })

  onBeforeUnmount(() => {
    unbind()
  })

  return {
    bubble,
    hide
  }
}
