import { ref, unref, watch } from 'vue'
import { specialPracticeSubjectNameMap, useSpecialPracticeTreeSelectors } from './useSpecialPracticeTreeSelectors'

export { specialPracticeSubjectNameMap }

export function useSpecialPracticeTree({ subjectConfig, questions, onSyncDrawerList, initialSelection = {} } = {}) {
  const initialSubject = String(initialSelection?.subject || unref(subjectConfig)?.[0]?.key || 'ds').trim() || 'ds'
  const initialChapterId = String(initialSelection?.chapter || 'all').trim() || 'all'
  const initialPointId = initialChapterId === 'all'
    ? 'all'
    : String(initialSelection?.point || 'all').trim() || 'all'

  const currentSubject = ref(initialSubject)
  const selectedChapterId = ref(initialChapterId)
  const selectedPointId = ref(initialPointId)
  const keyword = ref('')
  const expandedChapterMap = ref({})
  const manualExpandedChapterMap = ref({})

  const {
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
    applySelection({
      subject: subjectKey,
      chapterId: 'all',
      pointId: 'all'
    })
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

  function ensureChapterExpandedForSelection(chapterId = selectedChapterId.value, options = {}) {
    const targetChapterId = String(chapterId || 'all').trim() || 'all'
    if (targetChapterId === 'all' || keyword.value.trim()) return
    if (options.respectManual && manualExpandedChapterMap.value[targetChapterId] === false) return

    const chapterExists = currentTree.value?.chapters?.some((chapter) => chapter.id === targetChapterId)
    if (!chapterExists) return

    setChapterExpanded(targetChapterId, true)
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

  function applySelection({
    subject = currentSubject.value,
    chapterId = selectedChapterId.value,
    pointId = selectedPointId.value
  } = {}) {
    const nextSubject = String(subject || currentSubject.value || '').trim()
    const nextChapterId = String(chapterId || 'all').trim() || 'all'
    const nextPointId = nextChapterId === 'all'
      ? 'all'
      : String(pointId || 'all').trim() || 'all'

    if (nextSubject && currentSubject.value !== nextSubject) {
      currentSubject.value = nextSubject
      keyword.value = ''
      manualExpandedChapterMap.value = {}
      expandedChapterMap.value = {}
    }

    selectedChapterId.value = nextChapterId
    selectedPointId.value = nextPointId
    ensureChapterExpandedForSelection(nextChapterId)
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
    currentTree,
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
    applySelection,
    ensureChapterExpandedForSelection,
    toggleChapter,
    handleChapterClick,
    chooseChapter,
    choosePoint
  }
}
