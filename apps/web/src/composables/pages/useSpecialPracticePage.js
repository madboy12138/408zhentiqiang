import { computed, nextTick, ref, toRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getSyllabusPointMeta } from '../../data/questionBank/syllabus'
import { normalizeExamCode } from '../../router/examRouteContext'
import {
  buildPracticeLocation,
  isSamePracticeSelection,
  isSamePracticeTarget,
  normalizePracticeSubject,
  normalizePracticeRouteSelection,
  readPracticeRouteSelection
} from '../../router/practiceRouteContext'
import { useKnowledgeGuideStore } from '../../stores/useKnowledgeGuideStore'
import { buildSpecialPracticeTree } from '../../utils/specialPracticeTreeBuilder'
import { useSpecialPracticeResponsive } from '../useSpecialPracticeResponsive'
import { useSpecialPracticeTree } from '../useSpecialPracticeTree'

function buildPracticeTreesBySubject(subjectConfig = [], questions = []) {
  return (Array.isArray(subjectConfig) ? subjectConfig : []).reduce((map, subject) => {
    const subjectKey = String(subject?.key || '').trim()
    if (!subjectKey) return map

    map[subjectKey] = buildSpecialPracticeTree({
      subjectConfig,
      subjectQuestions: (Array.isArray(questions) ? questions : []).filter((question) => question.subject === subjectKey),
      currentSubject: subjectKey
    })
    return map
  }, {})
}

function findPointSelectionInTree(tree, pointId) {
  const normalizedPointId = String(pointId || '').trim()
  if (!tree || !normalizedPointId) return null

  for (const chapter of tree.chapters || []) {
    for (const point of chapter.points || []) {
      if (point.pointId === normalizedPointId) {
        return {
          chapterId: chapter.id,
          pointId: point.id
        }
      }
    }
  }

  return null
}

export function useSpecialPracticePage(props, emit) {
  const route = useRoute()
  const router = useRouter()
  const subjectConfigRef = toRef(props, 'subjectConfig')
  const questionsRef = toRef(props, 'questions')
  const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
  const initialRouteSelection = readPracticeRouteSelection(route.query)
  const syncingFromRoute = ref(false)
  const routeSelectionAppliedOnce = ref(false)

  const treeState = useSpecialPracticeTree({
    subjectConfig: subjectConfigRef,
    questions: questionsRef,
    initialSelection: initialRouteSelection,
    onSyncDrawerList: (entries) => emit('sync-drawer-list', entries)
  })

  const knowledgeGuideStore = useKnowledgeGuideStore()
  const currentGuideQuery = computed(() => ({
    examCode: selectedExamCode.value,
    section: treeState.currentSubject.value,
    chapterId: treeState.selectedChapter.value?.id || '',
    pointId: treeState.selectedPoint.value?.pointId || ''
  }))
  const currentGuideState = computed(() => knowledgeGuideStore.getGuideState(currentGuideQuery.value))

  const responsiveState = useSpecialPracticeResponsive({
    subjectConfig: subjectConfigRef,
    currentSubject: treeState.currentSubject,
    initialContentMode: initialRouteSelection.mode
  })

  const practiceTreesBySubject = computed(() => buildPracticeTreesBySubject(subjectConfigRef.value, questionsRef.value))
  const routeSelection = computed(() => readPracticeRouteSelection(route.query))
  const canonicalRouteSelection = computed(() => {
    const selection = routeSelection.value
    return normalizePracticeRouteSelection(selection, practiceTreesBySubject.value[selection.subject])
  })
  const uiSelection = computed(() => ({
    examCode: selectedExamCode.value,
    subject: treeState.currentSubject.value,
    chapter: treeState.selectedChapterId.value,
    point: treeState.selectedPointId.value,
    mode: responsiveState.contentMode.value
  }))

  function buildCanonicalPracticeLocation(selection) {
    return buildPracticeLocation(selection, practiceTreesBySubject.value[selection.subject])
  }

  async function replacePracticeRouteIfNeeded(selection) {
    const target = buildCanonicalPracticeLocation(selection)
    if (isSamePracticeTarget(route, target)) return
    await router.replace(target)
  }

  function applyRouteSelection(selection) {
    if (treeState.currentSubject.value !== selection.subject) {
      responsiveState.setSubjectMotionDirection(selection.subject)
    }

    if (!isSamePracticeSelection(uiSelection.value, selection)) {
      treeState.applySelection({
        subject: selection.subject,
        chapterId: selection.chapter,
        pointId: selection.point
      })
    } else {
      treeState.ensureChapterExpandedForSelection(selection.chapter, {
        respectManual: routeSelectionAppliedOnce.value
      })
    }

    if (responsiveState.contentMode.value !== selection.mode) {
      responsiveState.setContentMode(selection.mode)
    }

    routeSelectionAppliedOnce.value = true
  }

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

  function resolvePointSelectionByPointId(pointId) {
    const normalizedPointId = String(pointId || '').trim()
    if (!normalizedPointId) return null

    const pointMeta = getSyllabusPointMeta(normalizedPointId, {
      examCode: selectedExamCode.value
    })
    const resolvedSubject = normalizePracticeSubject(pointMeta?.sectionCode, selectedExamCode.value)
    if (resolvedSubject) {
      const subjectMatch = findPointSelectionInTree(practiceTreesBySubject.value[resolvedSubject], pointMeta?.id || normalizedPointId)
      if (subjectMatch) {
        return {
          subject: resolvedSubject,
          chapterId: subjectMatch.chapterId,
          pointId: subjectMatch.pointId
        }
      }
    }

    for (const [subject, tree] of Object.entries(practiceTreesBySubject.value || {})) {
      const fallbackMatch = findPointSelectionInTree(tree, normalizedPointId)
      if (fallbackMatch) {
        return {
          subject,
          chapterId: fallbackMatch.chapterId,
          pointId: fallbackMatch.pointId
        }
      }
    }

    return null
  }

  function choosePointByPointId(pointId) {
    const resolved = resolvePointSelectionByPointId(pointId)
    if (!resolved) return false

    treeState.applySelection({
      subject: resolved.subject,
      chapterId: resolved.chapterId,
      pointId: resolved.pointId
    })
    responsiveState.focusGuidePanel({ preserveMode: responsiveState.contentMode.value === 'practice' })
    return true
  }

  watch(
    canonicalRouteSelection,
    async (selection) => {
      syncingFromRoute.value = true
      try {
        applyRouteSelection(selection)
        await replacePracticeRouteIfNeeded(selection)
        await nextTick()
      } finally {
        syncingFromRoute.value = false
      }
    },
    { immediate: true }
  )

  watch(uiSelection, (selection) => {
    if (syncingFromRoute.value) return
    const canonicalSelection = normalizePracticeRouteSelection(selection, practiceTreesBySubject.value[selection.subject])
    void replacePracticeRouteIfNeeded(canonicalSelection)
  })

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
    choosePointByPointId,
    currentGuideQuery,
    currentGuideState,
    handleChapterClick,
    pickSubject,
    toggleChapter: treeState.toggleChapter
  }
}
