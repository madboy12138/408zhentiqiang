import { reactive, ref } from 'vue'
import { fetchQuestionYears, fetchQuestionsByYear } from '../repositories/questionRepository'

let questionBankStore

function normalizeAffectedYears(yearsInput) {
  const sourceYears = Array.isArray(yearsInput) ? yearsInput : [yearsInput]
  return [...new Set(sourceYears.map((item) => Number(item)).filter((item) => Number.isFinite(item) && item > 0))]
}

function createQuestionBankStore() {
  const years = ref([])
  const loading = ref(false)
  const errorText = ref('')
  const questionsByYear = reactive({})
  const requestStateByYear = reactive({})
  const requestErrorByYear = reactive({})
  const retryTimerByYear = reactive({})
  const pendingForceReloadByYear = reactive({})

  function clearRetry(year) {
    if (!retryTimerByYear[year]) return
    clearTimeout(retryTimerByYear[year])
    retryTimerByYear[year] = null
  }

  function scheduleRetry(year) {
    if (retryTimerByYear[year]) return

    retryTimerByYear[year] = setTimeout(() => {
      retryTimerByYear[year] = null
      ensureYear(year, { force: true })
    }, 3000)
  }

  async function initYears(selectedYearRef = null) {
    loading.value = true
    errorText.value = ''

    try {
      const remoteYears = await fetchQuestionYears()
      years.value = remoteYears

      if (selectedYearRef && remoteYears.length > 0 && !remoteYears.includes(selectedYearRef.value)) {
        selectedYearRef.value = remoteYears[0]
      }

      return remoteYears
    } catch (error) {
      if (!years.value.length) {
        years.value = []
      }
      errorText.value = error?.message || '获取年份失败，请稍后重试'
      throw error
    } finally {
      loading.value = false
    }
  }

  async function ensureYear(year, options = {}) {
    const { force = false } = options
    const normalizedYear = Number(year)
    if (!Number.isFinite(normalizedYear) || normalizedYear <= 0) return []

    if (requestStateByYear[normalizedYear] === 'loading') {
      if (force) {
        pendingForceReloadByYear[normalizedYear] = true
      }
      return questionsByYear[normalizedYear] || []
    }

    if (!force && requestStateByYear[normalizedYear] === 'success') {
      return questionsByYear[normalizedYear] || []
    }

    if (force) {
      clearRetry(normalizedYear)
      pendingForceReloadByYear[normalizedYear] = false
    }

    requestStateByYear[normalizedYear] = 'loading'
    requestErrorByYear[normalizedYear] = ''

    try {
      const remoteList = await fetchQuestionsByYear(normalizedYear)
      questionsByYear[normalizedYear] = remoteList
      requestStateByYear[normalizedYear] = 'success'
      clearRetry(normalizedYear)
      return remoteList
    } catch (error) {
      if (!Array.isArray(questionsByYear[normalizedYear])) {
        questionsByYear[normalizedYear] = []
      }
      requestStateByYear[normalizedYear] = 'failed'
      requestErrorByYear[normalizedYear] = error?.message || '获取题库失败，请稍后重试'
      scheduleRetry(normalizedYear)
      throw error
    } finally {
      if (pendingForceReloadByYear[normalizedYear]) {
        pendingForceReloadByYear[normalizedYear] = false
        ensureYear(normalizedYear, { force: true })
      }
    }
  }

  function getQuestionsByYearCached(year) {
    const normalizedYear = Number(year)
    return Array.isArray(questionsByYear[normalizedYear]) ? questionsByYear[normalizedYear] : []
  }

  function refreshAffectedYears(yearsInput = []) {
    const affectedYears = normalizeAffectedYears(yearsInput)
    if (!affectedYears.length) return Promise.resolve([])
    return Promise.allSettled(affectedYears.map((year) => ensureYear(year, { force: true })))
  }

  return {
    years,
    loading,
    errorText,
    questionsByYear,
    requestStateByYear,
    requestErrorByYear,
    initYears,
    ensureYear,
    getQuestionsByYearCached,
    refreshAffectedYears
  }
}

export function useQuestionBankStore() {
  if (!questionBankStore) {
    questionBankStore = createQuestionBankStore()
  }

  return questionBankStore
}
