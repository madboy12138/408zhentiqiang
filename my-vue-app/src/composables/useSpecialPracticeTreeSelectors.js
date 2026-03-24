import { computed, unref } from 'vue'
import {
  buildChapterQuestionIdMap,
  buildGroupedSelectedQuestions,
  buildSpecialPracticeDrawerEntries,
  buildSpecialPracticePointStats,
  buildSpecialPracticeTree,
  compareSpecialPracticeQuestionOrder,
  filterSpecialPracticeTree,
  formatSpecialPracticePointProgress,
  highlightSpecialPracticeKeyword,
  specialPracticeSubjectNameMap
} from '../utils/specialPracticeTreeBuilder'

export { specialPracticeSubjectNameMap }

export function useSpecialPracticeTreeSelectors({
  subjectConfig,
  questions,
  currentSubject,
  selectedChapterId,
  selectedPointId,
  keyword
} = {}) {
  const subjectQuestions = computed(() => {
    return (unref(questions) || []).filter((question) => question.subject === currentSubject.value)
  })

  const currentTree = computed(() => {
    return buildSpecialPracticeTree({
      subjectConfig: unref(subjectConfig) || [],
      subjectQuestions: subjectQuestions.value,
      currentSubject: currentSubject.value
    })
  })

  const chapterQuestionIdMap = computed(() => buildChapterQuestionIdMap(currentTree.value))

  const filteredTree = computed(() => filterSpecialPracticeTree(currentTree.value, keyword.value))

  const selectedChapter = computed(() => {
    if (!filteredTree.value || selectedChapterId.value === 'all') return null
    return filteredTree.value.chapters.find((chapter) => chapter.id === selectedChapterId.value) || null
  })

  const selectedPoint = computed(() => {
    if (!selectedChapter.value || selectedPointId.value === 'all') return null
    return selectedChapter.value.points.find((point) => point.id === selectedPointId.value) || null
  })

  const selectedQuestions = computed(() => {
    let pool = subjectQuestions.value

    if (selectedChapterId.value !== 'all') {
      const chapterKeys = new Set(chapterQuestionIdMap.value[selectedChapterId.value] || [])
      pool = pool.filter((question) => chapterKeys.has(question.key))
    }

    if (selectedPoint.value) {
      const pointKeys = new Set(selectedPoint.value.questionIds)
      pool = pool.filter((question) => pointKeys.has(question.key))
    }

    return pool
  })

  const guideChapters = computed(() => filteredTree.value?.chapters || [])

  const currentPanelTitle = computed(() => {
    if (selectedPoint.value?.name) return selectedPoint.value.name
    if (selectedChapter.value) return `${selectedChapter.value.shortName || selectedChapter.value.name} · 全部考点`
    return '全部考点'
  })

  const orderedSelectedQuestions = computed(() => {
    return selectedQuestions.value.slice().sort(compareSpecialPracticeQuestionOrder)
  })

  const groupedSelectedQuestions = computed(() => buildGroupedSelectedQuestions(orderedSelectedQuestions.value))

  const drawerEntries = computed(() => buildSpecialPracticeDrawerEntries(orderedSelectedQuestions.value))

  const questionMap = computed(() => {
    return new Map(subjectQuestions.value.map((question) => [question.key, question]))
  })

  const pointStats = computed(() => buildSpecialPracticePointStats(filteredTree.value, questionMap.value))

  function highlightKeyword(text) {
    return highlightSpecialPracticeKeyword(text, keyword.value)
  }

  function pointProgressText(pointId) {
    return formatSpecialPracticePointProgress(pointStats.value[pointId])
  }

  return {
    subjectQuestions,
    currentTree,
    filteredTree,
    selectedChapter,
    selectedPoint,
    selectedQuestions,
    guideChapters,
    currentPanelTitle,
    groupedSelectedQuestions,
    drawerEntries,
    pointStats,
    highlightKeyword,
    pointProgressText
  }
}
