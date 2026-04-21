import { computed, ref, watch } from 'vue'
import { searchNotes } from '../../repositories/userNoteRepository'

const DEFAULT_DEBOUNCE_MS = 300

export function useNoteSearch({ examCode, keyword, debounceMs = DEFAULT_DEBOUNCE_MS } = {}) {
  const hits = ref([])
  const keywords = ref([])
  const total = ref(0)
  const loadState = ref('idle')
  const error = ref(null)

  let debounceTimer = null
  let activeRequestId = 0

  const effectiveKeyword = computed(() => String(keyword?.value || '').trim())
  const effectiveExamCode = computed(() => String(examCode?.value || '').trim())

  function reset() {
    hits.value = []
    keywords.value = []
    total.value = 0
    loadState.value = 'idle'
    error.value = null
  }

  function cancelPending() {
    if (debounceTimer) {
      clearTimeout(debounceTimer)
      debounceTimer = null
    }
  }

  async function runSearch(kw, code) {
    const requestId = ++activeRequestId
    loadState.value = 'loading'
    error.value = null
    try {
      const payload = await searchNotes({ examCode: code, keyword: kw })
      if (requestId !== activeRequestId) return
      hits.value = Array.isArray(payload?.hits) ? payload.hits : []
      keywords.value = Array.isArray(payload?.keywords) ? payload.keywords : []
      total.value = Number(payload?.total || hits.value.length)
      loadState.value = 'ready'
    } catch (err) {
      if (requestId !== activeRequestId) return
      hits.value = []
      keywords.value = []
      total.value = 0
      loadState.value = 'error'
      error.value = err?.message || '笔记搜索失败，请稍后再试。'
    }
  }

  watch(
    [effectiveKeyword, effectiveExamCode],
    ([kw, code]) => {
      cancelPending()
      if (!kw || !code) {
        activeRequestId++
        reset()
        return
      }
      debounceTimer = setTimeout(() => {
        debounceTimer = null
        runSearch(kw, code)
      }, debounceMs)
    },
    { immediate: true }
  )

  function retry() {
    cancelPending()
    const kw = effectiveKeyword.value
    const code = effectiveExamCode.value
    if (!kw || !code) return Promise.resolve()
    return runSearch(kw, code)
  }

  return {
    hits,
    keywords,
    total,
    loadState,
    error,
    retry
  }
}
