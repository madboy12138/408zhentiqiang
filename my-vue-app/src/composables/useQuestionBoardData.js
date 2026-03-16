/**
 * useQuestionBoardData
 * 题库数据与展示态派生（题目列表、选中题、错题分组与统计）。
 */
import { computed, reactive, watch } from 'vue'
import { fetchQuestionsByYear } from '../services/questionApi'

export function useQuestionBoardData({
  years,
  selectedYear,
  selectedQuestionId,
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
  const retryTimerByYear = reactive({})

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
    if (requestStateByYear[normalizedYear] === 'loading') return
    if (!force && requestStateByYear[normalizedYear] === 'success') return

    requestStateByYear[normalizedYear] = 'loading'
    try {
      const remoteList = await fetchQuestionsByYear(normalizedYear)
      remoteQuestionsByYear[normalizedYear] = remoteList
      requestStateByYear[normalizedYear] = 'success'

      if (retryTimerByYear[normalizedYear]) {
        clearTimeout(retryTimerByYear[normalizedYear])
        retryTimerByYear[normalizedYear] = null
      }
    } catch {
      remoteQuestionsByYear[normalizedYear] = []
      requestStateByYear[normalizedYear] = 'failed'
      scheduleRetry(normalizedYear)
    }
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

  const currentYearQuestions = computed(() => getQuestionsFromSource(selectedYear.value))

  const allQuestions = computed(() => {
    return yearList.value.flatMap((year) => {
      const list = getQuestionsFromSource(year)
      return list.map((question) => ({
        ...question,
        year: question.year ?? year,
        key: `${question.year ?? year}-${question.id}`
      }))
    })
  })

  const selectedQuestion = computed(() => {
    if (!selectedQuestionId.value) return null
    return currentYearQuestions.value.find((question) => question.id === selectedQuestionId.value) || null
  })

  const questionList = computed(() => {
    return currentYearQuestions.value.map((question) => {
      const key = questionKey(question.id)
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
      const key = `${question.year}-${question.id}`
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
    if (yearList.value.length === 0) return '后端题库暂无年份数据。'
    if (questionList.value.length === 0) return '该年份暂无题目。'
    return '该年份暂无题目。'
  })

  const specialEmptyText = computed(() => {
    if (allQuestionsWithState.value.length === 0) return '当前暂无可用于专项刷题的题目。'
    return '当前筛选条件下暂无题目。'
  })

  const drawerIdList = computed(() => {
    if (viewMode.value === 'year') {
      return questionList.value.map((question) => question.id)
    }

    if (viewMode.value === 'wrong') {
      return wrongGroupedBySubject.value.flatMap((group) =>
        group.questions.map((question) => ({
          id: question.id,
          year: question.year
        }))
      )
    }

    return currentYearQuestions.value.map((question) => question.id)
  })

  return {
    selectedQuestion,
    questionList,
    allQuestionsWithState,
    wrongGroupedBySubject,
    questionEmptyText,
    specialEmptyText,
    drawerIdList
  }
}
