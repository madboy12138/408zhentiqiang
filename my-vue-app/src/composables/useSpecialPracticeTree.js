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

  function toggleChapter(chapterId) {
    const nextValue = !(manualExpandedChapterMap.value[chapterId] ?? expandedChapterMap.value[chapterId] ?? true)
    manualExpandedChapterMap.value = {
      ...manualExpandedChapterMap.value,
      [chapterId]: nextValue
    }
    expandedChapterMap.value = {
      ...expandedChapterMap.value,
      [chapterId]: nextValue
    }
  }

  function chooseChapter(chapterId) {
    selectedChapterId.value = chapterId
    selectedPointId.value = 'all'
  }

  function choosePoint(chapterId, pointId) {
    selectedChapterId.value = chapterId
    selectedPointId.value = pointId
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
    chooseChapter,
    choosePoint
  }
}
