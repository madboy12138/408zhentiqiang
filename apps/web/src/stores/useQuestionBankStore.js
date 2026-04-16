import { computed, reactive, ref } from 'vue'
import {
  fetchQuestionYears,
  fetchQuestionsBySection,
  fetchQuestionsByUids,
  fetchQuestionsByYear
} from '../repositories/questionRepository'
import { compareQuestionById } from '../normalizers/questionNormalizer'

// 题库 store 负责年份目录和按年份缓存的题目列表。
// 它把并发请求去重、失败重试和强制刷新都收口到一起，避免视图层重复写这些控制逻辑。

let questionBankStore

function normalizeAffectedYears(yearsInput) {
  // 统一清洗成合法年份数组，供批量刷新和同步入口复用。
  const sourceYears = Array.isArray(yearsInput) ? yearsInput : [yearsInput]
  return [...new Set(sourceYears.map((item) => Number(item)).filter((item) => Number.isFinite(item) && item > 0))]
}

function createQuestionBankStore() {
  const activeExamCode = ref('')
  const yearsByExam = reactive({})
  const loading = ref(false)
  const errorText = ref('')
  const questionsByYear = reactive({})
  const questionsByUid = reactive({})
  const requestStateByYear = reactive({})
  const requestErrorByYear = reactive({})
  const requestStateBySubject = reactive({})
  const requestErrorBySubject = reactive({})
  const retryTimerByYear = reactive({})
  const pendingForceReloadByYear = reactive({})
  const years = computed(() => {
    const examCode = String(activeExamCode.value || '').trim()
    return Array.isArray(yearsByExam[examCode]) ? yearsByExam[examCode] : []
  })

  function resolveExamCode(examCode = '') {
    return String(examCode || '').trim()
  }

  function setActiveExamCode(examCode = '') {
    activeExamCode.value = String(examCode || '').trim()
    return activeExamCode.value
  }

  function buildExamScopedKey(examCode, value) {
    return `${String(examCode || '').trim()}::${String(value || '').trim()}`
  }

  function clearRetry(examCode, year) {
    const key = buildExamScopedKey(examCode, year)
    if (!retryTimerByYear[key]) return
    clearTimeout(retryTimerByYear[key])
    retryTimerByYear[key] = null
  }

  function scheduleRetry(examCode, year) {
    const key = buildExamScopedKey(examCode, year)
    if (retryTimerByYear[key]) return

    // 失败后延迟重试，既避免瞬时错误把界面锁死，也避免立刻无限重试打爆接口。
    retryTimerByYear[key] = setTimeout(() => {
      retryTimerByYear[key] = null
      ensureYear(year, { force: true, examCode })
    }, 3000)
  }

  function mergeQuestionList(examCode, list = [], options = {}) {
    const { replaceYears = [] } = options
    const replaceYearSet = new Set(
      replaceYears.map((year) => Number(year)).filter((year) => Number.isFinite(year) && year > 0)
    )
    const affectedYears = new Set()

    replaceYearSet.forEach((year) => {
      Object.entries(questionsByUid).forEach(([uid, question]) => {
        if (String(question?.examCode || '') === String(examCode || '') && Number(question?.year || 0) === year) {
          delete questionsByUid[uid]
        }
      })
    })

    ;(Array.isArray(list) ? list : []).forEach((question) => {
      const year = Number(question?.year || 0)
      if (!Number.isFinite(year) || year <= 0 || !question?.questionUid) return
      affectedYears.add(year)
      questionsByUid[question.questionUid] = question
    })

    replaceYearSet.forEach((year) => affectedYears.add(year))

    affectedYears.forEach((year) => {
      const cacheKey = buildExamScopedKey(examCode, year)
      const existingList = replaceYearSet.has(year) ? [] : (questionsByYear[cacheKey] || [])
      const map = new Map()
      existingList.forEach((question) => {
        if (question?.questionUid) {
          map.set(question.questionUid, question)
        }
      })
      Object.values(questionsByUid).forEach((question) => {
        if (
          String(question?.examCode || '') === String(examCode || '') &&
          Number(question?.year || 0) === Number(year) &&
          question?.questionUid
        ) {
          map.set(question.questionUid, question)
        }
      })
      questionsByYear[cacheKey] = [...map.values()].sort(compareQuestionById)
    })
  }

  async function initYears(selectedYearRef = null, examCode = '') {
    void selectedYearRef
    const normalizedExamCode = resolveExamCode(examCode)
    if (!normalizedExamCode) {
      setActiveExamCode('')
      return []
    }
    setActiveExamCode(normalizedExamCode)

    loading.value = true
    errorText.value = ''

    try {
      // 年份目录是题库工作区的入口数据；未传 examCode 时直接清空上下文，不做隐式回填。
      const remoteYears = await fetchQuestionYears(normalizedExamCode)
      yearsByExam[normalizedExamCode] = remoteYears
      return remoteYears
    } catch (error) {
      if (!Array.isArray(yearsByExam[normalizedExamCode])) {
        yearsByExam[normalizedExamCode] = []
      }
      errorText.value = error?.message || '获取年份失败，请稍后重试'
      throw error
    } finally {
      loading.value = false
    }
  }

  async function ensureYear(year, options = {}) {
    const { force = false, examCode = '' } = options
    const normalizedExamCode = resolveExamCode(examCode)
    const normalizedYear = Number(year)
    if (!normalizedExamCode || !Number.isFinite(normalizedYear) || normalizedYear <= 0) {
      if (!normalizedExamCode) setActiveExamCode('')
      return []
    }
    setActiveExamCode(normalizedExamCode)
    const cacheKey = buildExamScopedKey(normalizedExamCode, normalizedYear)

    if (requestStateByYear[cacheKey] === 'loading') {
      // 正在加载时不重复起请求；若调用方要求强刷，先记一个补发标记，
      // 等当前请求结束后再发起下一轮。
      if (force) {
        pendingForceReloadByYear[cacheKey] = true
      }
      return questionsByYear[cacheKey] || []
    }

    if (!force && requestStateByYear[cacheKey] === 'success') {
      return questionsByYear[cacheKey] || []
    }

    if (force) {
      clearRetry(normalizedExamCode, normalizedYear)
      pendingForceReloadByYear[cacheKey] = false
    }

    requestStateByYear[cacheKey] = 'loading'
    requestErrorByYear[cacheKey] = ''

    try {
      const remoteList = await fetchQuestionsByYear(normalizedExamCode, normalizedYear)
      mergeQuestionList(normalizedExamCode, remoteList, { replaceYears: [normalizedYear] })
      requestStateByYear[cacheKey] = 'success'
      clearRetry(normalizedExamCode, normalizedYear)
      return remoteList
    } catch (error) {
      if (!Array.isArray(questionsByYear[cacheKey])) {
        questionsByYear[cacheKey] = []
      }
      requestStateByYear[cacheKey] = 'failed'
      requestErrorByYear[cacheKey] = error?.message || '获取题库失败，请稍后重试'
      // 失败后保留空数组占位，避免下游读取时在 undefined 和 [] 之间来回判空。
      scheduleRetry(normalizedExamCode, normalizedYear)
      throw error
    } finally {
      if (pendingForceReloadByYear[cacheKey]) {
        pendingForceReloadByYear[cacheKey] = false
        ensureYear(normalizedYear, { force: true, examCode: normalizedExamCode })
      }
    }
  }

  async function ensureSubject(subject, options = {}) {
    const { force = false, examCode = '' } = options
    const normalizedExamCode = resolveExamCode(examCode)
    const normalizedSubject = String(subject || '').trim()
    if (!normalizedExamCode || !normalizedSubject) {
      if (!normalizedExamCode) setActiveExamCode('')
      return []
    }
    setActiveExamCode(normalizedExamCode)
    const cacheKey = buildExamScopedKey(normalizedExamCode, normalizedSubject)

    if (requestStateBySubject[cacheKey] === 'loading') {
      return []
    }

    if (!force && requestStateBySubject[cacheKey] === 'success') {
      return Object.values(questionsByUid).filter(
        (question) => question.examCode === normalizedExamCode && question.subject === normalizedSubject
      )
    }

    requestStateBySubject[cacheKey] = 'loading'
    requestErrorBySubject[cacheKey] = ''

    try {
      const remoteList = await fetchQuestionsBySection(normalizedExamCode, normalizedSubject)
      mergeQuestionList(normalizedExamCode, remoteList)
      requestStateBySubject[cacheKey] = 'success'
      return remoteList
    } catch (error) {
      requestStateBySubject[cacheKey] = 'failed'
      requestErrorBySubject[cacheKey] = error?.message || '获取题库失败，请稍后重试'
      throw error
    }
  }

  async function ensureQuestionUids(questionUids = [], options = {}) {
    const { force = false, examCode = '' } = options
    const normalizedExamCode = resolveExamCode(examCode)
    const requestedUids = [...new Set(
      (Array.isArray(questionUids) ? questionUids : [])
        .map((item) => String(item || '').trim())
        .filter(Boolean)
    )]
    if (!normalizedExamCode) {
      setActiveExamCode('')
      return []
    }
    setActiveExamCode(normalizedExamCode)
    const missingUids = force ? requestedUids : requestedUids.filter((uid) => !questionsByUid[uid])
    if (!missingUids.length) {
      return requestedUids.map((uid) => questionsByUid[uid]).filter(Boolean)
    }

    const remoteList = await fetchQuestionsByUids(normalizedExamCode, missingUids)
    mergeQuestionList(normalizedExamCode, remoteList)
    return requestedUids.map((uid) => questionsByUid[uid]).filter(Boolean)
  }

  function getQuestionsByYearCached(year, examCode = '') {
    const normalizedExamCode = resolveExamCode(examCode)
    const normalizedYear = Number(year)
    const cacheKey = buildExamScopedKey(normalizedExamCode, normalizedYear)
    return Array.isArray(questionsByYear[cacheKey]) ? questionsByYear[cacheKey] : []
  }

  function getQuestionsByUidsCached(questionUids = []) {
    return (Array.isArray(questionUids) ? questionUids : [])
      .map((uid) => questionsByUid[String(uid || '').trim()])
      .filter(Boolean)
  }

  function refreshAffectedYears(yearsInput = [], options = {}) {
    const normalizedExamCode = resolveExamCode(options?.examCode)
    if (!normalizedExamCode) {
      setActiveExamCode('')
      return Promise.resolve([])
    }
    setActiveExamCode(normalizedExamCode)
    const affectedYears = normalizeAffectedYears(yearsInput)
    if (!affectedYears.length) return Promise.resolve([])
    // 批量刷新用于题库管理端或同步场景，只关心尽力刷新，不要求任一年失败就整体 reject。
    return Promise.allSettled(
      affectedYears.map((year) => ensureYear(year, { force: true, examCode: normalizedExamCode }))
    )
  }

  return {
    activeExamCode,
    years,
    loading,
    errorText,
    questionsByYear,
    questionsByUid,
    requestStateByYear,
    requestErrorByYear,
    requestStateBySubject,
    requestErrorBySubject,
    initYears,
    ensureYear,
    ensureSubject,
    ensureQuestionUids,
    getQuestionsByYearCached,
    getQuestionsByUidsCached,
    refreshAffectedYears
  }
}

export function useQuestionBankStore() {
  if (!questionBankStore) {
    questionBankStore = createQuestionBankStore()
  }

  return questionBankStore
}
