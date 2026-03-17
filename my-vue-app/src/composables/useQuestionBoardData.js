/**
 * useQuestionBoardData
 * 题库数据与展示态派生（题目列表、选中题、错题分组与统计）。
 */
import { computed, onBeforeUnmount, reactive, watch } from 'vue'
import { fetchQuestionsByYear } from '../services/questionApi'
import { buildQuestionNavEntry, getQuestionKey } from '../utils/questionIdentity'

export function useQuestionBoardData({
  years,
  selectedYear,
  selectedQuestionUid,
  viewMode,
  subjectConfig,
  questionStatus,
  choiceAnswers,
  submittedMap,
  wrongCollection,
  questionKey,
  formatCollectionTime
}) {
  const yearList = computed(() => {
    if (Array.isArray(years)) return years
    if (Array.isArray(years?.value)) return years.value
    return []
  })

  const remoteQuestionsByYear = reactive({})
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
      ensureRemoteYear(year, { force: true })
    }, 3000)
  }

  async function ensureRemoteYear(year, options = {}) {
    const { force = false } = options
    const normalizedYear = Number(year)
    if (!Number.isFinite(normalizedYear) || normalizedYear <= 0) return
    if (requestStateByYear[normalizedYear] === 'loading') {
      if (force) {
        pendingForceReloadByYear[normalizedYear] = true
      }
      return
    }
    if (!force && requestStateByYear[normalizedYear] === 'success') return

    if (force) {
      clearRetry(normalizedYear)
      pendingForceReloadByYear[normalizedYear] = false
    }

    requestStateByYear[normalizedYear] = 'loading'
    requestErrorByYear[normalizedYear] = ''
    try {
      const remoteList = await fetchQuestionsByYear(normalizedYear)
      remoteQuestionsByYear[normalizedYear] = remoteList
      requestStateByYear[normalizedYear] = 'success'
      clearRetry(normalizedYear)
    } catch (error) {
      if (!Array.isArray(remoteQuestionsByYear[normalizedYear])) {
        remoteQuestionsByYear[normalizedYear] = []
      }
      requestStateByYear[normalizedYear] = 'failed'
      requestErrorByYear[normalizedYear] = error?.message || '获取题库失败，请稍后重试'
      scheduleRetry(normalizedYear)
    } finally {
      if (pendingForceReloadByYear[normalizedYear]) {
        pendingForceReloadByYear[normalizedYear] = false
        ensureRemoteYear(normalizedYear, { force: true })
      }
    }
  }

  function normalizeAffectedYears(yearsInput) {
    const sourceYears = Array.isArray(yearsInput) ? yearsInput : [yearsInput]
    return [...new Set(sourceYears.map((item) => Number(item)).filter((item) => Number.isFinite(item) && item > 0))]
  }

  function getQuestionsFromSource(year) {
    const normalizedYear = Number(year)
    const remoteList = remoteQuestionsByYear[normalizedYear]
    if (Array.isArray(remoteList)) return remoteList
    return []
  }

  watch(
    () => selectedYear.value,
    (year) => {
      ensureRemoteYear(year)
    },
    { immediate: true }
  )

  watch(
    yearList,
    (yearList) => {
      yearList.forEach((year) => {
        ensureRemoteYear(year)
      })
    },
    { immediate: true }
  )

  onBeforeUnmount(() => {
    Object.keys(retryTimerByYear).forEach((year) => {
      clearRetry(year)
    })
  })

  const currentYearQuestions = computed(() => getQuestionsFromSource(selectedYear.value))
  const currentYearRequestState = computed(() => {
    const normalizedYear = Number(selectedYear.value)
    if (!Number.isFinite(normalizedYear) || normalizedYear <= 0) return 'idle'
    if (requestStateByYear[normalizedYear]) return requestStateByYear[normalizedYear]
    if (Array.isArray(remoteQuestionsByYear[normalizedYear])) return 'success'
    return 'loading'
  })
  const currentYearErrorText = computed(() => {
    const normalizedYear = Number(selectedYear.value)
    if (!Number.isFinite(normalizedYear) || normalizedYear <= 0) return ''
    return requestErrorByYear[normalizedYear] || ''
  })

  const allQuestions = computed(() => {
    return yearList.value.flatMap((year) => {
      const list = getQuestionsFromSource(year)
      return list.map((question) => ({
        ...question,
        year: question.year ?? year,
        key: getQuestionKey(question, question.year ?? year)
      }))
    })
  })

  const selectedQuestion = computed(() => {
    if (!selectedQuestionUid.value) return null
    return currentYearQuestions.value.find((question) => getQuestionKey(question) === selectedQuestionUid.value) || null
  })

  const questionList = computed(() => {
    return currentYearQuestions.value.map((question) => {
      const key = questionKey(question)
      const selectedAnswer = question.type === 'choice' ? choiceAnswers[key] || null : null
      return {
        ...question,
        subject: question.subject,
        status: questionStatus[key] || '未做',
        isDone: Boolean(submittedMap[key]),
        isCorrect: selectedAnswer ? selectedAnswer === question.answer : null,
        isWrongCollected: Boolean(wrongCollection[key]?.collected),
        wrongCount: wrongCollection[key]?.count || 0,
        wrongLastTriggeredAt: wrongCollection[key]?.lastTriggeredAt || null,
        wrongLastTriggeredText: formatCollectionTime(wrongCollection[key]?.lastTriggeredAt || null)
      }
    })
  })

  const allQuestionsWithState = computed(() => {
    return allQuestions.value.map((question) => {
      const key = questionKey(question)
      const selectedAnswer = question.type === 'choice' ? choiceAnswers[key] || null : null
      return {
        ...question,
        status: questionStatus[key] || '未做',
        isDone: Boolean(submittedMap[key]),
        isCorrect: selectedAnswer ? selectedAnswer === question.answer : null,
        isWrongCollected: Boolean(wrongCollection[key]?.collected),
        wrongCount: wrongCollection[key]?.count || 0,
        wrongLastTriggeredAt: wrongCollection[key]?.lastTriggeredAt || null,
        wrongLastTriggeredText: formatCollectionTime(wrongCollection[key]?.lastTriggeredAt || null)
      }
    })
  })

  const allQuestionMap = computed(() => {
    const map = new Map()
    allQuestions.value.forEach((question) => {
      map.set(question.key, question)
    })
    return map
  })

  const wrongCollectedQuestions = computed(() => {
    const list = []

    Object.entries(wrongCollection).forEach(([key, meta]) => {
      if (!meta?.collected) return

      const question = allQuestionMap.value.get(key)
      if (!question) return

      const status = questionStatus[key] || '未做'

      list.push({
        ...question,
        status,
        isDone: Boolean(submittedMap[key]),
        isWrongCollected: true,
        wrongCount: meta.count || 0,
        wrongLastTriggeredAt: meta.lastTriggeredAt || null,
        wrongLastTriggeredText: formatCollectionTime(meta.lastTriggeredAt || null)
      })
    })

    return list
  })

  const wrongGroupedBySubject = computed(() => {
    return subjectConfig.map((subject) => {
      const list = wrongCollectedQuestions.value
        .filter((question) => question.subject === subject.key)
        .sort((a, b) => {
          const timeDiff = (b.wrongLastTriggeredAt || 0) - (a.wrongLastTriggeredAt || 0)
          if (timeDiff !== 0) return timeDiff
          return a.id - b.id
        })
      return {
        ...subject,
        count: list.length,
        questions: list
      }
    })
  })

  const questionEmptyText = computed(() => {
    if (yearList.value.length === 0) return '暂时还没有可切换的年份目录。'
    if (questionList.value.length === 0) return '该年份暂无题目。'
    return '该年份暂无题目。'
  })

  const specialEmptyText = computed(() => {
    if (allQuestionsWithState.value.length === 0) return '当前暂无可用于专项刷题的题目。'
    return '当前筛选条件下暂无题目。'
  })

  const drawerIdList = computed(() => {
    if (viewMode.value === 'year') {
      return questionList.value.map((question) => buildQuestionNavEntry(question))
    }

    if (viewMode.value === 'wrong') {
      return wrongGroupedBySubject.value.flatMap((group) => group.questions.map((question) => buildQuestionNavEntry(question)))
    }

    return currentYearQuestions.value.map((question) => buildQuestionNavEntry(question))
  })

  function retryCurrentYear() {
    return ensureRemoteYear(selectedYear.value, { force: true })
  }

  function refreshAffectedYears(yearsInput = []) {
    const affectedYears = normalizeAffectedYears(yearsInput)
    if (!affectedYears.length) return Promise.resolve([])
    return Promise.allSettled(affectedYears.map((year) => ensureRemoteYear(year, { force: true })))
  }

  return {
    selectedQuestion,
    questionList,
    allQuestionsWithState,
    wrongGroupedBySubject,
    questionEmptyText,
    specialEmptyText,
    drawerIdList,
    currentYearRequestState,
    currentYearErrorText,
    retryCurrentYear,
    refreshAffectedYears
  }
}
