import { computed } from 'vue'
import { questionUsesOptionSelection } from '../question-types/registry'
import { buildQuestionNavEntry, getQuestionKey } from '../utils/questionIdentity'

// 题板页面的纯派生选择器。这里不直接发请求，只负责把题库缓存、
// 作答状态和错题本元数据组合成视图层可直接消费的结构。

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
    // 先把按年份缓存的题目摊平成统一列表，并为每题补齐稳定 key，
    // 这样后续跨年份查找、抽屉导航和错题映射都能共用同一身份。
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

    // 优先按稳定 key 命中；如果当前还携带年份上下文，则继续按年份缩小范围，
    // 避免同一题号跨年份场景下误选到别的题。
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
    // 这里把题目基础数据和作答/错题状态整合到一起，供题板列表直接渲染，
    // 这样组件层不需要自己再拼状态。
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

    // 错题本元数据以 key 为主索引，这里把它反查回题目实体，
    // 生成错题工作区和抽屉复用的题目列表。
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
          // 错题本分组内优先按最近触发时间排序，同时间再按题号稳定兜底。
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
    // 抽屉导航只关心题目身份，不需要整道题的完整结构，
    // 因此在这里提前压缩为导航 entry。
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
