import { reactive, ref } from 'vue'
import {
  fetchQuestionYears,
  fetchQuestionsBySubject,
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
  const years = ref([])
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

  function clearRetry(year) {
    if (!retryTimerByYear[year]) return
    clearTimeout(retryTimerByYear[year])
    retryTimerByYear[year] = null
  }

  function scheduleRetry(year) {
    if (retryTimerByYear[year]) return

    // 失败后延迟重试，既避免瞬时错误把界面锁死，也避免立刻无限重试打爆接口。
    retryTimerByYear[year] = setTimeout(() => {
      retryTimerByYear[year] = null
      ensureYear(year, { force: true })
    }, 3000)
  }

  function mergeQuestionList(list = [], options = {}) {
    const { replaceYears = [] } = options
    const replaceYearSet = new Set(
      replaceYears.map((year) => Number(year)).filter((year) => Number.isFinite(year) && year > 0)
    )
    const affectedYears = new Set()

    replaceYearSet.forEach((year) => {
      Object.entries(questionsByUid).forEach(([uid, question]) => {
        if (Number(question?.year || 0) === year) {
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
      const existingList = replaceYearSet.has(year) ? [] : (questionsByYear[year] || [])
      const map = new Map()
      existingList.forEach((question) => {
        if (question?.questionUid) {
          map.set(question.questionUid, question)
        }
      })
      Object.values(questionsByUid).forEach((question) => {
        if (Number(question?.year || 0) === Number(year) && question?.questionUid) {
          map.set(question.questionUid, question)
        }
      })
      questionsByYear[year] = [...map.values()].sort(compareQuestionById)
    })
  }

  async function initYears(selectedYearRef = null) {
    loading.value = true
    errorText.value = ''

    try {
      // 年份目录是题库工作区的入口数据；如果当前选中年份已失效，这里顺手纠正。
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
      // 正在加载时不重复起请求；若调用方要求强刷，先记一个补发标记，
      // 等当前请求结束后再发起下一轮。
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
      mergeQuestionList(remoteList, { replaceYears: [normalizedYear] })
      requestStateByYear[normalizedYear] = 'success'
      clearRetry(normalizedYear)
      return remoteList
    } catch (error) {
      if (!Array.isArray(questionsByYear[normalizedYear])) {
        questionsByYear[normalizedYear] = []
      }
      requestStateByYear[normalizedYear] = 'failed'
      requestErrorByYear[normalizedYear] = error?.message || '获取题库失败，请稍后重试'
      // 失败后保留空数组占位，避免下游读取时在 undefined 和 [] 之间来回判空。
      scheduleRetry(normalizedYear)
      throw error
    } finally {
      if (pendingForceReloadByYear[normalizedYear]) {
        pendingForceReloadByYear[normalizedYear] = false
        ensureYear(normalizedYear, { force: true })
      }
    }
  }

  async function ensureSubject(subject, options = {}) {
    const { force = false } = options
    const normalizedSubject = String(subject || '').trim()
    if (!normalizedSubject) return []

    if (requestStateBySubject[normalizedSubject] === 'loading') {
      return []
    }

    if (!force && requestStateBySubject[normalizedSubject] === 'success') {
      return Object.values(questionsByUid).filter((question) => question.subject === normalizedSubject)
    }

    requestStateBySubject[normalizedSubject] = 'loading'
    requestErrorBySubject[normalizedSubject] = ''

    try {
      const remoteList = await fetchQuestionsBySubject(normalizedSubject)
      mergeQuestionList(remoteList)
      requestStateBySubject[normalizedSubject] = 'success'
      return remoteList
    } catch (error) {
      requestStateBySubject[normalizedSubject] = 'failed'
      requestErrorBySubject[normalizedSubject] = error?.message || '获取题库失败，请稍后重试'
      throw error
    }
  }

  async function ensureQuestionUids(questionUids = [], options = {}) {
    const { force = false } = options
    const requestedUids = [...new Set(
      (Array.isArray(questionUids) ? questionUids : [])
        .map((item) => String(item || '').trim())
        .filter(Boolean)
    )]
    const missingUids = force ? requestedUids : requestedUids.filter((uid) => !questionsByUid[uid])
    if (!missingUids.length) {
      return requestedUids.map((uid) => questionsByUid[uid]).filter(Boolean)
    }

    const remoteList = await fetchQuestionsByUids(missingUids)
    mergeQuestionList(remoteList)
    return requestedUids.map((uid) => questionsByUid[uid]).filter(Boolean)
  }

  function getQuestionsByYearCached(year) {
    const normalizedYear = Number(year)
    return Array.isArray(questionsByYear[normalizedYear]) ? questionsByYear[normalizedYear] : []
  }

  function getQuestionsByUidsCached(questionUids = []) {
    return (Array.isArray(questionUids) ? questionUids : [])
      .map((uid) => questionsByUid[String(uid || '').trim()])
      .filter(Boolean)
  }

  function refreshAffectedYears(yearsInput = []) {
    const affectedYears = normalizeAffectedYears(yearsInput)
    if (!affectedYears.length) return Promise.resolve([])
    // 批量刷新用于题库管理端或同步场景，只关心尽力刷新，不要求任一年失败就整体 reject。
    return Promise.allSettled(affectedYears.map((year) => ensureYear(year, { force: true })))
  }

  return {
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
