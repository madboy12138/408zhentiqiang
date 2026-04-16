import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  clearMockExamLandingHeroSnapshot,
  readMockExamLandingHeroSnapshot,
  writeMockExamLandingHeroSnapshot
} from '../../adapters/mockExamLandingHeroStorage'
import { useAuth } from '../useAuth'
import { useExamEventStream } from '../useExamEventStream'
import { useMockExamGlobalOverview } from '../useMockExamGlobalOverview'
import { useMockExamLandingPresentation } from '../useMockExamLandingPresentation'
import { useQuestionBankLoader } from '../useQuestionBankLoader'
import {
  buildMockExamLandingLocation,
  buildMockExamResultLocation,
  buildMockExamReviewLocation,
  buildMockExamSessionLocation,
  normalizeMockExamYear
} from '../../router/mockExamRouteContext'
import { normalizeExamCode } from '../../router/examRouteContext'
import { useMockExamLandingStore } from '../../stores/useMockExamLandingStore'
import { useQuestionBankStore } from '../../stores/useQuestionBankStore'

export function useMockExamPage() {
  const route = useRoute()
  const router = useRouter()
  const auth = useAuth()
  const questionBankStore = useQuestionBankStore()
  const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
  const selectedYear = ref(normalizeMockExamYear(route.query.year))
  const isLoggedIn = auth.isLoggedIn
  const userAccount = auth.userAccount
  const cachedHeroSnapshot = ref(null)
  const resumeConflictDialogOpen = ref(false)
  const resumeConflictSession = ref(null)
  const landingStream = useExamEventStream({
    onEvent(eventName, payload) {
      if (eventName === 'ping') return
      if (String(payload?.examCode || '') !== String(selectedExamCode.value || '')) return
      if (Number(payload?.year || 0) !== Number(selectedYear.value)) return
      scheduleLandingReload()
    }
  })
  let landingReloadTimer = null
  let landingRetryTimer = null

  useQuestionBankLoader({
    questionBankStore,
    selectedYear,
    selectedExamCode
  })

  const landingStore = useMockExamLandingStore()
  const presentation = useMockExamLandingPresentation({
    years: questionBankStore.years,
    selectedYear,
    currentSession: landingStore.currentSession,
    historyItems: landingStore.historyItems,
    statsPayload: landingStore.statsPayload,
    historyHydratedOnce: landingStore.historyHydratedOnce,
    cachedHeroSnapshot
  })
  const { globalOverviewPanel } = useMockExamGlobalOverview({
    examStatsPayload: landingStore.statsPayload,
    overviewStatsPayload: landingStore.overviewStatsPayload,
    questionYears: questionBankStore.years
  })

  function replaceLandingYearQuery(year) {
    return router.replace(buildMockExamLandingLocation(year, selectedExamCode.value))
  }

  watch(
    () => auth.isLoggedIn.value,
    (loggedIn) => {
      if (!loggedIn) {
        landingStore.resetLandingState()
        return
      }

      void landingStore.loadLandingData({ examCode: selectedExamCode.value, forceStats: true }).catch(() => {})
    },
    { immediate: true }
  )

  watch(
    () => selectedExamCode.value,
    (examCode) => {
      if (!auth.isLoggedIn.value || !examCode) {
        landingStore.resetLandingState()
        return
      }
      void landingStore.loadLandingData({ examCode, forceStats: true }).catch(() => {})
    },
    { immediate: true }
  )

  watch(
    () => [questionBankStore.years.value.slice(), route.query.year],
    ([years, routeYear]) => {
      if (!years.length) return
      const requestedYear = normalizeMockExamYear(routeYear)
      const nextYear = years.includes(requestedYear) ? requestedYear : years[0]
      if (selectedYear.value !== nextYear) {
        selectedYear.value = nextYear
      }
      if (requestedYear !== nextYear) {
        void replaceLandingYearQuery(nextYear)
      }
    },
    { immediate: true }
  )

  function updateSelectedYear(year) {
    const numericYear = Number(year || 0)
    const nextYear = questionBankStore.years.value.includes(numericYear) ? numericYear : selectedYear.value
    if (!nextYear) return
    selectedYear.value = nextYear
    if (normalizeMockExamYear(route.query.year) !== nextYear) {
      void replaceLandingYearQuery(nextYear)
    }
  }

  const heroBannerStateLabel = computed(() => {
    if (presentation.heroBannerActionMode.value === 'view_result') return '批改中'
    if (presentation.heroBannerActionMode.value === 'review') return '待复盘'
    return ''
  })

  const heroBannerVisible = computed(
    () => presentation.heroActionResolved.value && presentation.heroBannerActionMode.value !== 'pending'
  )

  function goToSession(sessionId, year = selectedYear.value) {
    if (!sessionId) return
    router.push(buildMockExamSessionLocation(sessionId, year, selectedExamCode.value))
  }

  function goToResult(sessionId, year = selectedYear.value) {
    if (!sessionId) return
    router.push(buildMockExamResultLocation(sessionId, year, selectedExamCode.value))
  }

  function goToReview(sessionId, scope = 'reviewable', from = 'landing', year = selectedYear.value) {
    if (!sessionId) return
    router.push(
      buildMockExamReviewLocation(sessionId, {
        scope,
        from,
        year,
        examCode: selectedExamCode.value
      })
    )
  }

  function goToStartDestination(startResult, year = selectedYear.value) {
    const sessionId = Number(startResult?.sessionId || 0)
    if (!sessionId) return

    if (startResult?.destination === 'result') {
      goToResult(sessionId, year)
      return
    }
    if (startResult?.destination === 'review') {
      goToReview(sessionId, 'reviewable', 'landing', year)
      return
    }
    goToSession(sessionId, year)
  }

  function closeResumeConflictDialog() {
    resumeConflictDialogOpen.value = false
    resumeConflictSession.value = null
  }

  function handleStartResult(startResult, year = selectedYear.value) {
    if (startResult?.destination === 'resume_conflict') {
      resumeConflictSession.value = startResult?.conflictSession || {
        id: Number(startResult?.sessionId || 0),
        year: Number(year || 0),
        usedMinutes: 0
      }
      resumeConflictDialogOpen.value = Boolean(resumeConflictSession.value?.id)
      return
    }
    goToStartDestination(startResult, year)
  }

  function confirmResumeConflict() {
    const sessionId = Number(resumeConflictSession.value?.id || 0)
    const year = Number(resumeConflictSession.value?.year || selectedYear.value || 0)
    closeResumeConflictDialog()
    if (!sessionId) return
    goToSession(sessionId, year)
  }

  async function handlePrimaryAction() {
    if (
      landingStore.currentSession.value?.id &&
      Number(landingStore.currentSession.value.year) === Number(selectedYear.value)
    ) {
      goToSession(landingStore.currentSession.value.id, landingStore.currentSession.value.year)
      return
    }
    const startResult = await landingStore.startExam(selectedYear.value, selectedExamCode.value)
    handleStartResult(startResult, selectedYear.value)
  }

  async function handleRecommendation() {
    if (presentation.recommendation.value.action === 'resume') {
      goToSession(
        landingStore.currentSession.value?.id || 0,
        landingStore.currentSession.value?.year || selectedYear.value
      )
      return
    }
    const startResult = await landingStore.startExam(presentation.recommendation.value.year, selectedExamCode.value)
    handleStartResult(startResult, presentation.recommendation.value.year)
  }

  async function handleHeroBannerAction() {
    if (!heroBannerVisible.value) return

    if (presentation.heroBannerActionMode.value === 'resume' && landingStore.currentSession.value?.id) {
      goToSession(landingStore.currentSession.value.id, landingStore.currentSession.value.year)
      return
    }
    if (presentation.heroBannerActionMode.value === 'view_result') {
      goToResult(
        presentation.selectedYearUpdatingSession.value?.id || cachedHeroSnapshot.value?.sessionId || 0,
        presentation.selectedYearUpdatingSession.value?.year || selectedYear.value
      )
      return
    }
    if (presentation.heroBannerActionMode.value === 'review') {
      goToReview(
        presentation.selectedYearReviewSession.value?.id || cachedHeroSnapshot.value?.sessionId || 0,
        'reviewable',
        'landing',
        presentation.selectedYearReviewSession.value?.year || selectedYear.value
      )
      return
    }
    await handlePrimaryAction()
  }

  function openHistoryResult(item) {
    if (!item?.id || item?.status === 'abandoned') return
    goToResult(item.id, item.year || selectedYear.value)
  }

  function openHistoryReview(item) {
    if (!item?.id || item.status === 'in_progress' || item.status === 'abandoned') return
    goToReview(item.id, 'reviewable', 'landing', item.year || selectedYear.value)
  }

  watch(
    () => [isLoggedIn.value, userAccount.value, selectedExamCode.value, selectedYear.value],
    () => {
      if (!isLoggedIn.value) {
        cachedHeroSnapshot.value = null
        return
      }
      cachedHeroSnapshot.value = readMockExamLandingHeroSnapshot(
        userAccount.value,
        selectedExamCode.value,
        selectedYear.value
      )
    },
    { immediate: true }
  )

  watch(
    () => [
      isLoggedIn.value,
      userAccount.value,
      selectedExamCode.value,
      selectedYear.value,
      presentation.heroActionResolved.value,
      presentation.heroBannerActionMode.value,
      presentation.selectedYearSummary.value,
      presentation.heroBannerText.value
    ],
    () => {
      if (!isLoggedIn.value || !userAccount.value) {
        cachedHeroSnapshot.value = null
        return
      }

      if (!presentation.heroActionResolved.value) {
        return
      }

      const actionMode = presentation.heroBannerActionMode.value
      if (['resume', 'view_result', 'review'].includes(actionMode)) {
        const sessionId =
          actionMode === 'resume'
            ? Number(landingStore.currentSession.value?.id || 0)
            : actionMode === 'view_result'
              ? Number(presentation.selectedYearUpdatingSession.value?.id || 0)
              : Number(presentation.selectedYearReviewSession.value?.id || 0)

        if (sessionId > 0) {
          const nextSnapshot = {
            year: Number(selectedYear.value || 0),
            actionMode,
            summaryText: String(presentation.selectedYearSummary.value || ''),
            bannerText: String(presentation.heroBannerText.value || ''),
            sessionId
          }
          cachedHeroSnapshot.value = nextSnapshot
          writeMockExamLandingHeroSnapshot(userAccount.value, selectedExamCode.value, selectedYear.value, nextSnapshot)
          return
        }
      }

      cachedHeroSnapshot.value = null
      clearMockExamLandingHeroSnapshot(userAccount.value, selectedExamCode.value, selectedYear.value)
    },
    { immediate: true }
  )

  function clearLandingReloadTimer() {
    if (!landingReloadTimer) return
    window.clearTimeout(landingReloadTimer)
    landingReloadTimer = null
  }

  function clearLandingRetryTimer() {
    if (!landingRetryTimer) return
    window.clearTimeout(landingRetryTimer)
    landingRetryTimer = null
  }

  function scheduleLandingReload() {
    clearLandingReloadTimer()
    landingReloadTimer = window.setTimeout(() => {
      void landingStore.loadLandingData({ examCode: selectedExamCode.value, forceStats: true }).catch(() => {})
    }, 180)
  }

  function scheduleLandingRetry() {
    clearLandingRetryTimer()
    if (!isLoggedIn.value) return
    if (!landingStore.landingErrorText.value) return
    landingRetryTimer = window.setTimeout(() => {
      void landingStore.loadLandingData({ examCode: selectedExamCode.value, forceStats: true }).catch(() => {})
    }, 5000)
  }

  watch(
    () => [isLoggedIn.value, selectedExamCode.value, selectedYear.value],
    ([loggedIn, examCode, year]) => {
      if (!loggedIn || !examCode || !year) {
        landingStream.disconnect()
        return
      }
      void landingStream.connect({
        channel: 'landing_year',
        examCode,
        year: Number(year)
      })
    },
    { immediate: true }
  )

  watch(
    () => landingStore.landingErrorText.value,
    (landingError) => {
      if (landingError) {
        scheduleLandingRetry()
        return
      }
      clearLandingRetryTimer()
    },
    { immediate: true }
  )

  onBeforeUnmount(() => {
    landingStream.disconnect()
    clearLandingReloadTimer()
    clearLandingRetryTimer()
  })

  return {
    ...landingStore,
    ...presentation,
    goToSession,
    heroBannerStateLabel,
    heroBannerVisible,
    resumeConflictDialogOpen,
    resumeConflictSession,
    historyHydratedOnce: landingStore.historyHydratedOnce,
    isLoggedIn,
    openLoginDialog: auth.openLoginDialog,
    selectedYear,
    updateSelectedYear,
    handlePrimaryAction,
    handleRecommendation,
    handleHeroBannerAction,
    closeResumeConflictDialog,
    confirmResumeConflict,
    openHistoryResult,
    openHistoryReview,
    globalOverviewPanel
  }
}
