import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  fetchNote,
  saveNote,
  polishSnippet as polishSnippetRequest
} from '../../repositories/userNoteRepository'

// 客户端与服务端都按 20KB 限制；保留一点缓冲给末尾换行与粘贴抖动。
const CONTENT_MAX_BYTES = 20 * 1024
const AUTOSAVE_DEBOUNCE_MS = 1500

function byteLength(text) {
  if (typeof TextEncoder !== 'undefined') {
    return new TextEncoder().encode(text || '').length
  }
  return (text || '').length
}

export function useUserNote({ examCode, pointId }) {
  const content = ref('')
  const savedContent = ref('')
  const lastSavedAt = ref(null)
  const loadState = ref('idle') // idle | loading | ready | error
  const loadError = ref('')
  const saveState = ref('idle') // idle | saving | saved | error
  const saveError = ref('')

  let saveTimer = null
  let inflightSave = null
  let pendingAfterInflight = false
  let unloadListener = null
  let loadToken = 0

  const isReady = computed(() => loadState.value === 'ready')
  const isDirty = computed(() => content.value !== savedContent.value)
  const hasPointContext = computed(() => Boolean(examCode?.value && pointId?.value))

  function clearTimer() {
    if (saveTimer !== null) {
      clearTimeout(saveTimer)
      saveTimer = null
    }
  }

  async function load() {
    if (!hasPointContext.value) {
      content.value = ''
      savedContent.value = ''
      lastSavedAt.value = null
      loadState.value = 'idle'
      loadError.value = ''
      return
    }

    const token = ++loadToken
    loadState.value = 'loading'
    loadError.value = ''
    try {
      const payload = await fetchNote({
        examCode: examCode.value,
        pointId: pointId.value
      })
      if (token !== loadToken) return
      const text = payload?.contentMarkdown || ''
      content.value = text
      savedContent.value = text
      lastSavedAt.value = payload?.updatedAt ?? null
      loadState.value = 'ready'
      saveState.value = 'idle'
      saveError.value = ''
    } catch (error) {
      if (token !== loadToken) return
      loadState.value = 'error'
      loadError.value = error?.message || '笔记加载失败'
    }
  }

  async function runSave({ contentMarkdown, snapshotExamCode, snapshotPointId }) {
    saveState.value = 'saving'
    try {
      const payload = await saveNote({
        examCode: snapshotExamCode,
        pointId: snapshotPointId,
        contentMarkdown
      })
      // 保存期间用户可能又改了，只更新 savedContent 到已提交的那一份。
      savedContent.value = contentMarkdown
      lastSavedAt.value = payload?.updatedAt ?? Date.now()
      saveState.value = 'saved'
      saveError.value = ''
    } catch (error) {
      saveState.value = 'error'
      saveError.value = error?.message || '保存失败，请重试'
      throw error
    }
  }

  async function flush() {
    clearTimer()
    if (!hasPointContext.value) return
    if (content.value === savedContent.value && saveState.value !== 'error') return

    if (inflightSave) {
      pendingAfterInflight = true
      try {
        await inflightSave
      } catch {
        /* ignore, handled above */
      }
    }

    const snapshot = content.value
    const snapshotExamCode = examCode.value
    const snapshotPointId = pointId.value
    inflightSave = runSave({
      contentMarkdown: snapshot,
      snapshotExamCode,
      snapshotPointId
    }).finally(() => {
      inflightSave = null
      if (pendingAfterInflight) {
        pendingAfterInflight = false
        // 保存过程中又积攒了差异，立即再跑一次。
        flush().catch(() => {})
      }
    })
    return inflightSave
  }

  function scheduleAutosave() {
    if (!hasPointContext.value) return
    clearTimer()
    saveTimer = setTimeout(() => {
      saveTimer = null
      flush().catch(() => {})
    }, AUTOSAVE_DEBOUNCE_MS)
  }

  function setContent(next) {
    const value = typeof next === 'string' ? next : ''
    if (byteLength(value) > CONTENT_MAX_BYTES) {
      saveState.value = 'error'
      saveError.value = '笔记内容已超过 20KB 上限，请精简后再保存。'
      // 仍然更新本地文本，让用户看到自己输入的结果，但不触发自动保存。
      content.value = value
      return
    }
    content.value = value
    if (saveState.value === 'error') {
      saveError.value = ''
      saveState.value = 'idle'
    }
    scheduleAutosave()
  }

  function appendSnippet(snippet) {
    const block = String(snippet || '').trim()
    if (!block) return
    const current = content.value || ''
    const separator = current.endsWith('\n\n') || !current ? '' : current.endsWith('\n') ? '\n' : '\n\n'
    setContent(`${current}${separator}${block}\n`)
  }

  async function replaceRange({ marker, replacement }) {
    // 用于 AI 润色：先插入占位 marker，润色完成后把 marker 替换成真实片段。
    const source = content.value || ''
    if (!source.includes(marker)) return
    const next = source.replace(marker, replacement)
    setContent(next)
  }

  async function retry() {
    if (loadState.value === 'error') {
      await load()
      return
    }
    await flush()
  }

  async function polish({ rawText, pointTitle }) {
    return polishSnippetRequest({ rawText, pointTitle })
  }

  function installUnloadListener() {
    if (typeof window === 'undefined' || unloadListener) return
    unloadListener = (event) => {
      if (!hasPointContext.value) return
      if (content.value === savedContent.value) return
      // 只是提示用户不要直接关标签；sendBeacon 无法携带 Authorization，
      // 真正的同步保存只发生在组件 onBeforeUnmount 里。
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', unloadListener)
  }

  function removeUnloadListener() {
    if (typeof window === 'undefined' || !unloadListener) return
    window.removeEventListener('beforeunload', unloadListener)
    unloadListener = null
  }

  watch(
    () => [examCode?.value, pointId?.value],
    async (_next, _prev) => {
      // 切换知识点前先把当前内容落库，避免跨 pointId 丢数据。
      try {
        await flush()
      } catch {
        /* 失败也要继续切换，交给 saveState 指示 */
      }
      await load()
    },
    { immediate: true }
  )

  installUnloadListener()

  onBeforeUnmount(() => {
    flush().catch(() => {})
    clearTimer()
    removeUnloadListener()
  })

  return {
    content,
    savedContent,
    lastSavedAt,
    loadState,
    loadError,
    saveState,
    saveError,
    isReady,
    isDirty,
    hasPointContext,
    setContent,
    appendSnippet,
    replaceRange,
    flush,
    retry,
    polish
  }
}
