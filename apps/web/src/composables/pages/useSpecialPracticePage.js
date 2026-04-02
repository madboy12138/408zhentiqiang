import { computed, toRef, watch } from 'vue'
import { useKnowledgeGuideStore } from '../../stores/useKnowledgeGuideStore'
import { useSpecialPracticeResponsive } from '../useSpecialPracticeResponsive'
import { useSpecialPracticeTree } from '../useSpecialPracticeTree'

export function useSpecialPracticePage(props, emit) {
  const subjectConfigRef = toRef(props, 'subjectConfig')
  const questionsRef = toRef(props, 'questions')

  const treeState = useSpecialPracticeTree({
    subjectConfig: subjectConfigRef,
    questions: questionsRef,
    onSyncDrawerList: (entries) => emit('sync-drawer-list', entries)
  })

  const knowledgeGuideStore = useKnowledgeGuideStore()
  const currentGuideQuery = computed(() => ({
    subject: treeState.currentSubject.value,
    chapterId: treeState.selectedChapter.value?.id || '',
    pointId: treeState.selectedPoint.value?.pointId || ''
  }))
  const currentGuideState = computed(() => knowledgeGuideStore.getGuideState(currentGuideQuery.value))

  const responsiveState = useSpecialPracticeResponsive({
    subjectConfig: subjectConfigRef,
    currentSubject: treeState.currentSubject
  })

  function pickSubject(subjectKey) {
    if (treeState.currentSubject.value === subjectKey) {
      return
    }
    responsiveState.setSubjectMotionDirection(subjectKey)
    treeState.pickSubject(subjectKey)
    responsiveState.resetAfterSubjectSwitch()
  }

  function chooseChapter(chapterId) {
    treeState.chooseChapter(chapterId)
    responsiveState.focusGuidePanel({ preserveMode: responsiveState.contentMode.value === 'practice' })
  }

  function handleChapterClick(chapterId) {
    treeState.handleChapterClick(chapterId)
    responsiveState.focusGuidePanel({ preserveMode: responsiveState.contentMode.value === 'practice' })
  }

  function choosePoint(chapterId, pointId) {
    treeState.choosePoint(chapterId, pointId)
    responsiveState.focusGuidePanel({ preserveMode: responsiveState.contentMode.value === 'practice' })
  }

  watch(
    currentGuideQuery,
    (params) => {
      knowledgeGuideStore.ensureGuide(params).catch(() => {})
    },
    { immediate: true }
  )

  return {
    ...responsiveState,
    ...treeState,
    chooseChapter,
    choosePoint,
    currentGuideQuery,
    currentGuideState,
    handleChapterClick,
    pickSubject,
    toggleChapter: treeState.toggleChapter
  }
}
