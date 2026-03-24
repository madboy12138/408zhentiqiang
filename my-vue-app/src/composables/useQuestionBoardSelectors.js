import { computed } from 'vue'
import { questionUsesOptionSelection } from '../question-types/registry'
import { buildQuestionNavEntry, getQuestionKey } from '../utils/questionIdentity'

export function useQuestionBoardSelectors({
  years,
  selectedQuestionUid,
  selectedQuestionYear,
  subjectConfig,
  questionStatus,
  choiceAnswers,
  submittedMap,
  wrongCollection,
  questionKey,
  formatCollectionTime,
  getQuestionsForYear
}) {
  const yearList = computed(() => {
    if (Array.isArray(years)) return years
    if (Array.isArray(years?.value)) return years.value
    return []
  })

  const allQuestions = computed(() => {
    return yearList.value.flatMap((year) => {
      const list = typeof getQuestionsForYear === 'function' ? getQuestionsForYear(year) : []
      return list.map((question) => ({
        ...question,
        year: question.year ?? year,
        key: getQuestionKey(question, question.year ?? year)
      }))
    })
  })

  const selectedQuestion = computed(() => {
    if (!selectedQuestionUid?.value) return null

    return (
      allQuestions.value.find((question) => {
        const sameUid = getQuestionKey(question) === selectedQuestionUid.value
        if (!sameUid) return false

        const activeYear = Number(selectedQuestionYear?.value || 0)
        if (!Number.isFinite(activeYear) || activeYear <= 0) return true
        return Number(question.year || 0) === activeYear
      }) || null
    )
  })

  const allQuestionsWithState = computed(() => {
    return allQuestions.value.map((question) => {
      const key = questionKey(question)
      const selectedAnswer = questionUsesOptionSelection(question.type) ? choiceAnswers[key] || null : null

      return {
        ...question,
        status: questionStatus[key] || 'unanswered',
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

    Object.entries(wrongCollection || {}).forEach(([key, meta]) => {
      if (!meta?.collected) return

      const question = allQuestionMap.value.get(key)
      if (!question) return

      const status = questionStatus[key] || 'unanswered'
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
      const questions = wrongCollectedQuestions.value
        .filter((question) => question.subject === subject.key)
        .sort((left, right) => {
          const timeDiff = (right.wrongLastTriggeredAt || 0) - (left.wrongLastTriggeredAt || 0)
          if (timeDiff !== 0) return timeDiff
          return left.id - right.id
        })

      return {
        ...subject,
        count: questions.length,
        questions
      }
    })
  })

  const specialEmptyText = computed(() => {
    if (allQuestionsWithState.value.length === 0) return '当前暂无可用于专项刷题的题目。'
    return '当前筛选条件下暂无题目。'
  })

  const drawerIdList = computed(() =>
    wrongGroupedBySubject.value.flatMap((group) => group.questions.map((question) => buildQuestionNavEntry(question)))
  )

  return {
    allQuestions,
    selectedQuestion,
    allQuestionsWithState,
    wrongGroupedBySubject,
    specialEmptyText,
    drawerIdList
  }
}
