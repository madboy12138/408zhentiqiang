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
import { fetchOverviewStats } from '../../repositories/statsRepository'
import { useMockExamLandingStore } from '../../stores/useMockExamLandingStore'
import { useQuestionBankStore } from '../../stores/useQuestionBankStore'

export function useMockExamPage() {
  const route = useRoute()
  const router = useRouter()
  const auth = useAuth()
  const questionBankStore = useQuestionBankStore()
  const selectedYear = ref(Number(route.query.year || 0) || 0)
  const overviewStatsPayload = ref(null)
  const overviewLoading = ref(false)
  const overviewErrorText = ref('')
  const isLoggedIn = auth.isLoggedIn
  const userAccount = auth.userAccount
  const cachedHeroSnapshot = ref(null)
  const landingStream = useExamEventStream({
    onEvent(eventName, payload) {
      if (eventName === 'ping') return
      if (Number(payload?.year || 0) !== Number(selectedYear.value)) return
      scheduleLandingReload()
    }
  })
  let landingReloadTimer = null
  let landingRetryTimer = null

  useQuestionBankLoader({
    questionBankStore,
    selectedYear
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
    overviewStatsPayload,
    questionYears: questionBankStore.years
  })

  function normalizeYearQuery(value) {
    const numeric = Number(Array.isArray(value) ? value[0] : value || 0)
    return Number.isFinite(numeric) && numeric > 0 ? numeric : 0
  }

  function buildYearQuery(year, extraQuery = {}) {
    const query = { ...extraQuery }
    const numericYear = Number(year || 0)
    if (numericYear > 0) {
      query.year = String(numericYear)
    }
    return query
  }

  function replaceLandingYearQuery(year) {
    return router.replace({
      path: route.path,
      query: buildYearQuery(year, route.query)
    })
  }

  function resetOverviewState() {
    overviewStatsPayload.value = null
    overviewLoading.value = false
    overviewErrorText.value = ''
  }

  async function loadOverviewStats() {
    overviewLoading.value = true
    overviewErrorText.value = ''

    try {
      const payload = await fetchOverviewStats()
      overviewStatsPayload.value = payload
      return payload
    } catch (error) {
      overviewErrorText.value = error?.message || '获取学习总览失败，请稍后重试'
      overviewStatsPayload.value = null
      throw error
    } finally {
      overviewLoading.value = false
    }
  }

  watch(
    () => auth.isLoggedIn.value,
    (loggedIn) => {
      if (!loggedIn) {
        landingStore.resetLandingState()
        resetOverviewState()
        return
      }

      void Promise.allSettled([landingStore.loadLandingData({ forceStats: true }), loadOverviewStats()])
    },
    { immediate: true }
  )

  watch(
    () => [questionBankStore.years.value.slice(), route.query.year],
    ([years, routeYear]) => {
      if (!years.length) return
      const requestedYear = normalizeYearQuery(routeYear)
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
    if (normalizeYearQuery(route.query.year) !== nextYear) {
      void replaceLandingYearQuery(nextYear)
    }
  }

  const heroBannerStateLabel = computed(() => {
    if (presentation.heroBannerActionMode.value === 'view_result') return '主观题批改中'
    if (presentation.heroBannerActionMode.value === 'review') return '结果已生成'
    return ''
  })

  const heroBannerVisible = computed(
    () => presentation.heroActionResolved.value && presentation.heroBannerActionMode.value !== 'pending'
  )

  function goToSession(sessionId, year = selectedYear.value) {
    if (!sessionId) return
    router.push({
      path: `/mock-exam/session/${sessionId}`,
      query: buildYearQuery(year)
    })
  }

  function goToResult(sessionId, year = selectedYear.value) {
    if (!sessionId) return
    router.push({
      path: `/mock-exam/result/${sessionId}`,
      query: buildYearQuery(year)
    })
  }

  function goToReview(sessionId, scope = 'reviewable', from = 'landing', year = selectedYear.value) {
    if (!sessionId) return
    router.push({
      path: `/mock-exam/review/${sessionId}`,
      query: buildYearQuery(year, { scope, from })
    })
  }

  async function handlePrimaryAction() {
    if (
      landingStore.currentSession.value?.id &&
      Number(landingStore.currentSession.value.year) === Number(selectedYear.value)
    ) {
      goToSession(landingStore.currentSession.value.id, landingStore.currentSession.value.year)
      return
    }
    const sessionId = await landingStore.startExam(selectedYear.value)
    goToSession(sessionId, selectedYear.value)
  }

  async function handleRecommendation() {
    if (presentation.recommendation.value.action === 'resume') {
      goToSession(
        landingStore.currentSession.value?.id || 0,
        landingStore.currentSession.value?.year || selectedYear.value
      )
      return
    }
    const sessionId = await landingStore.startExam(presentation.recommendation.value.year)
    goToSession(sessionId, presentation.recommendation.value.year)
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
    if (!item?.id) return
    goToResult(item.id, item.year || selectedYear.value)
  }

  function openHistoryReview(item) {
    if (!item?.id || item.status === 'in_progress') return
    goToReview(item.id, 'reviewable', 'landing', item.year || selectedYear.value)
  }

  watch(
    () => [isLoggedIn.value, userAccount.value, selectedYear.value],
    () => {
      if (!isLoggedIn.value) {
        cachedHeroSnapshot.value = null
        return
      }
      cachedHeroSnapshot.value = readMockExamLandingHeroSnapshot(userAccount.value, selectedYear.value)
    },
    { immediate: true }
  )

  watch(
    () => [
      isLoggedIn.value,
      userAccount.value,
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
          writeMockExamLandingHeroSnapshot(userAccount.value, selectedYear.value, nextSnapshot)
          return
        }
      }

      cachedHeroSnapshot.value = null
      clearMockExamLandingHeroSnapshot(userAccount.value, selectedYear.value)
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
      void landingStore.loadLandingData({ forceStats: true })
    }, 180)
  }

  function scheduleLandingRetry() {
    clearLandingRetryTimer()
    if (!isLoggedIn.value) return
    if (
      !landingStore.currentSessionErrorText.value &&
      !landingStore.historyErrorText.value &&
      !landingStore.statsErrorText.value
    ) {
      return
    }
    landingRetryTimer = window.setTimeout(() => {
      void landingStore.loadLandingData({ forceStats: true })
    }, 5000)
  }

  watch(
    () => [isLoggedIn.value, selectedYear.value],
    ([loggedIn, year]) => {
      if (!loggedIn || !year) {
        landingStream.disconnect()
        return
      }
      void landingStream.connect({
        channel: 'landing_year',
        year: Number(year)
      })
    },
    { immediate: true }
  )

  watch(
    () => [
      landingStore.currentSessionErrorText.value,
      landingStore.historyErrorText.value,
      landingStore.statsErrorText.value
    ],
    ([currentError, historyError, statsError]) => {
      if (currentError || historyError || statsError) {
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
    historyHydratedOnce: landingStore.historyHydratedOnce,
    isLoggedIn,
    openLoginDialog: auth.openLoginDialog,
    selectedYear,
    updateSelectedYear,
    handlePrimaryAction,
    handleRecommendation,
    handleHeroBannerAction,
    openHistoryResult,
    openHistoryReview,
    globalOverviewPanel
  }
}
