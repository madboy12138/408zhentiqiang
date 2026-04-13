import { ref } from 'vue'
import { fetchExamYearlyStats } from '../repositories/examRepository'

let examStatsStore

function createExamStatsStore() {
  const statsPayload = ref(null)
  const loading = ref(false)
  const errorText = ref('')
  let pendingLoad = null
  let requestVersion = 0

  async function load(options = {}) {
    const { force = false, preserveOnError = false } = options

    if (pendingLoad) {
      return await pendingLoad
    }

    if (!force && statsPayload.value) {
      return statsPayload.value
    }

    const currentVersion = ++requestVersion
    loading.value = true
    errorText.value = ''

    const requestPromise = (async () => {
      try {
        const payload = await fetchExamYearlyStats()
        if (currentVersion === requestVersion) {
          statsPayload.value = payload
        }
        return payload
      } catch (error) {
        if (currentVersion === requestVersion) {
          errorText.value = error?.message || '获取考试统计失败，请稍后重试'
          if (!preserveOnError) {
            statsPayload.value = null
          }
        }
        throw error
      } finally {
        if (currentVersion === requestVersion) {
          loading.value = false
        }
        if (pendingLoad === requestPromise) {
          pendingLoad = null
        }
      }
    })()

    pendingLoad = requestPromise
    return await requestPromise
  }

  function reset() {
    requestVersion += 1
    pendingLoad = null
    statsPayload.value = null
    loading.value = false
    errorText.value = ''
  }

  function applyPayload(payload) {
    requestVersion += 1
    pendingLoad = null
    statsPayload.value = payload || null
    loading.value = false
    errorText.value = ''
  }

  function setError(message, options = {}) {
    const { preservePayload = true } = options
    requestVersion += 1
    pendingLoad = null
    loading.value = false
    errorText.value = message || '获取考试统计失败，请稍后重试'
    if (!preservePayload) {
      statsPayload.value = null
    }
  }

  return {
    statsPayload,
    loading,
    errorText,
    load,
    applyPayload,
    setError,
    reset
  }
}

export function useExamStatsStore() {
  if (!examStatsStore) {
    examStatsStore = createExamStatsStore()
  }

  return examStatsStore
}
