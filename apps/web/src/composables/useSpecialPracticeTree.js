import { ref, unref, watch } from 'vue'
import { specialPracticeSubjectNameMap, useSpecialPracticeTreeSelectors } from './useSpecialPracticeTreeSelectors'

export { specialPracticeSubjectNameMap }

export function useSpecialPracticeTree({ subjectConfig, questions, onSyncDrawerList } = {}) {
  const currentSubject = ref(unref(subjectConfig)?.[0]?.key || 'ds')
  const selectedChapterId = ref('all')
  const selectedPointId = ref('all')
  const keyword = ref('')
  const expandedChapterMap = ref({})
  const manualExpandedChapterMap = ref({})

  const {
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
  } = useSpecialPracticeTreeSelectors({
    subjectConfig,
    questions,
    currentSubject,
    selectedChapterId,
    selectedPointId,
    keyword
  })

  function clearKeyword() {
    keyword.value = ''
  }

  function pickSubject(subjectKey) {
    currentSubject.value = subjectKey
    selectedChapterId.value = 'all'
    selectedPointId.value = 'all'
    keyword.value = ''
    manualExpandedChapterMap.value = {}
    expandedChapterMap.value = {}
  }

  function setChapterExpanded(chapterId, nextValue) {
    manualExpandedChapterMap.value = {
      ...manualExpandedChapterMap.value,
      [chapterId]: nextValue
    }
    expandedChapterMap.value = {
      ...expandedChapterMap.value,
      [chapterId]: nextValue
    }
  }

  function toggleChapter(chapterId) {
    if (keyword.value.trim()) {
      return
    }
    const nextValue = !(manualExpandedChapterMap.value[chapterId] ?? expandedChapterMap.value[chapterId] ?? true)
    setChapterExpanded(chapterId, nextValue)
  }

  function chooseChapter(chapterId) {
    selectedChapterId.value = chapterId
    selectedPointId.value = 'all'
  }

  function handleChapterClick(chapterId) {
    if (chapterId === 'all') {
      chooseChapter('all')
      return
    }

    const queryActive = Boolean(keyword.value.trim())
    const isExpanded = Boolean(manualExpandedChapterMap.value[chapterId] ?? expandedChapterMap.value[chapterId] ?? false)
    const isChapterAllSelected = selectedChapterId.value === chapterId && selectedPointId.value === 'all'

    chooseChapter(chapterId)

    if (queryActive) {
      return
    }

    if (!isExpanded) {
      setChapterExpanded(chapterId, true)
      return
    }

    if (!isChapterAllSelected) {
      setChapterExpanded(chapterId, true)
      return
    }

    setChapterExpanded(chapterId, false)
  }

  function choosePoint(chapterId, pointId) {
    selectedChapterId.value = chapterId
    selectedPointId.value = pointId
    if (!keyword.value.trim()) {
      setChapterExpanded(chapterId, true)
    }
  }

  function syncExpandedChapterState(tree) {
    if (!tree) return

    const queryActive = Boolean(keyword.value.trim())
    const nextManual = { ...manualExpandedChapterMap.value }
    const nextExpanded = { ...expandedChapterMap.value }

    tree.chapters.forEach((chapter) => {
      if (!(chapter.id in nextManual)) {
        nextManual[chapter.id] = false
      }
      nextExpanded[chapter.id] = queryActive ? true : nextManual[chapter.id]
    })

    manualExpandedChapterMap.value = nextManual
    expandedChapterMap.value = nextExpanded
  }

  watch(
    filteredTree,
    (tree) => {
      syncExpandedChapterState(tree)
    },
    { immediate: true }
  )

  watch(
    drawerEntries,
    (entries) => {
      onSyncDrawerList?.(entries)
    },
    { immediate: true }
  )

  return {
    currentSubject,
    selectedChapterId,
    selectedPointId,
    keyword,
    expandedChapterMap,
    subjectNameMap: specialPracticeSubjectNameMap,
    filteredTree,
    selectedChapter,
    selectedPoint,
    selectedQuestions,
    guideChapters,
    currentPanelTitle,
    groupedSelectedQuestions,
    pointStats,
    highlightKeyword,
    clearKeyword,
    pointProgressText,
    pickSubject,
    toggleChapter,
    handleChapterClick,
    chooseChapter,
    choosePoint
  }
}
