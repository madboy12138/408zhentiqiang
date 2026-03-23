import { computed, ref, unref, watch } from 'vue'
import { createExamSession, fetchCurrentExamSession, fetchExamHistory, fetchExamYearlyStats } from '../services/examApi'

export function useMockExamLandingState({ isLoggedIn, selectedYear, requireLogin, updateSelectedYear } = {}) {
  const currentSessionLoading = ref(false)
  const historyLoading = ref(false)
  const statsLoading = ref(false)
  const currentSessionErrorText = ref('')
  const historyErrorText = ref('')
  const statsErrorText = ref('')
  const actionErrorText = ref('')
  const creating = ref(false)
  const currentSession = ref(null)
  const historyItems = ref([])
  const statsPayload = ref(null)
  const activeSessionId = ref(0)
  const resultSessionId = ref(0)
  const reviewSessionId = ref(0)
  const reviewScope = ref('reviewable')
  const reviewReturnTarget = ref('landing')
  const activeRecordTab = ref('timeline')
  const showAllCrossYearHistory = ref(false)
  const reviewBackLabel = computed(() =>
    reviewReturnTarget.value === 'result' && resultSessionId.value > 0 ? '返回考试结果' : '返回整卷模拟首页'
  )

  function resetLandingState() {
    currentSession.value = null
    historyItems.value = []
    statsPayload.value = null
    currentSessionErrorText.value = ''
    historyErrorText.value = ''
    statsErrorText.value = ''
    actionErrorText.value = ''
    activeSessionId.value = 0
    resultSessionId.value = 0
    reviewSessionId.value = 0
    reviewReturnTarget.value = 'landing'
  }

  async function loadCurrentSession() {
    currentSessionLoading.value = true
    currentSessionErrorText.value = ''
    try {
      currentSession.value = await fetchCurrentExamSession()
    } catch (error) {
      currentSessionErrorText.value = error?.message || '获取未完成考试失败，请稍后重试'
    } finally {
      currentSessionLoading.value = false
    }
  }

  async function loadHistory() {
    historyLoading.value = true
    historyErrorText.value = ''
    try {
      historyItems.value = await fetchExamHistory()
    } catch (error) {
      historyErrorText.value = error?.message || '获取考试记录失败，请稍后重试'
    } finally {
      historyLoading.value = false
    }
  }

  async function loadStats() {
    statsLoading.value = true
    statsErrorText.value = ''
    try {
      statsPayload.value = await fetchExamYearlyStats()
    } catch (error) {
      statsErrorText.value = error?.message || '获取考试统计失败，请稍后重试'
    } finally {
      statsLoading.value = false
    }
  }

  async function loadLandingData() {
    if (!unref(isLoggedIn)) {
      resetLandingState()
      return
    }

    await loadCurrentSession()
    await Promise.allSettled([loadHistory(), loadStats()])
  }

  async function startExam(year = unref(selectedYear)) {
    if (!unref(isLoggedIn)) {
      requireLogin?.()
      return
    }

    if (Number(year) !== Number(unref(selectedYear))) {
      updateSelectedYear?.(year)
    }

    creating.value = true
    actionErrorText.value = ''

    try {
      const payload = await createExamSession({ year, durationMinutes: 180 })
      activeSessionId.value = payload.session?.id || 0
      currentSession.value = payload.session
      await loadLandingData()
    } catch (error) {
      if (error?.status === 409 && Number(error?.sessionId || 0) > 0) {
        activeSessionId.value = Number(error.sessionId)
        await loadLandingData()
      } else {
        actionErrorText.value = error?.message || '开始模拟考试失败，请稍后重试'
      }
    } finally {
      creating.value = false
    }
  }

  function continueCurrentExam() {
    if (currentSession.value?.id) {
      activeSessionId.value = currentSession.value.id
    }
  }

  function openHistoryResult(item) {
    if (!item?.id) return
    if (item.status === 'in_progress') {
      activeSessionId.value = item.id
      return
    }
    resultSessionId.value = item.id
  }

  function openHistoryReview(item) {
    if (item?.id && item.status !== 'in_progress') {
      resultSessionId.value = 0
      reviewScope.value = 'reviewable'
      reviewReturnTarget.value = 'landing'
      reviewSessionId.value = item.id
    }
  }

  async function handleSessionSubmitted(payload) {
    activeSessionId.value = 0
    reviewSessionId.value = 0
    reviewScope.value = 'reviewable'
    reviewReturnTarget.value = 'landing'
    resultSessionId.value = Number(payload?.sessionId || 0)
    await loadLandingData()
  }

  async function handleBackToLanding() {
    activeSessionId.value = 0
    reviewReturnTarget.value = 'landing'
    await loadLandingData()
  }

  async function handleResultBack() {
    resultSessionId.value = 0
    reviewSessionId.value = 0
    reviewScope.value = 'reviewable'
    reviewReturnTarget.value = 'landing'
    await loadLandingData()
  }

  function handleStartReview(payload) {
    reviewReturnTarget.value = 'result'
    if (typeof payload === 'object' && payload !== null) {
      reviewScope.value = String(payload.scope || 'reviewable')
      reviewSessionId.value = Number(payload.sessionId || 0)
      return
    }

    reviewScope.value = 'reviewable'
    reviewSessionId.value = Number(payload || 0)
  }

  function handleReviewBack() {
    if (reviewReturnTarget.value === 'result' && resultSessionId.value > 0) {
      reviewSessionId.value = 0
      return
    }
    reviewSessionId.value = 0
    reviewReturnTarget.value = 'landing'
  }

  watch(
    () => Boolean(unref(isLoggedIn)),
    () => {
      loadLandingData()
    },
    { immediate: true }
  )

  watch(
    () => Number(unref(selectedYear) || 0),
    () => {
      activeRecordTab.value = 'timeline'
      showAllCrossYearHistory.value = false
    }
  )

  return {
    currentSessionLoading,
    historyLoading,
    statsLoading,
    currentSessionErrorText,
    historyErrorText,
    statsErrorText,
    actionErrorText,
    creating,
    currentSession,
    historyItems,
    statsPayload,
    activeSessionId,
    resultSessionId,
    reviewSessionId,
    reviewScope,
    reviewBackLabel,
    activeRecordTab,
    showAllCrossYearHistory,
    loadCurrentSession,
    loadHistory,
    loadStats,
    loadLandingData,
    startExam,
    continueCurrentExam,
    openHistoryResult,
    openHistoryReview,
    handleSessionSubmitted,
    handleBackToLanding,
    handleResultBack,
    handleStartReview,
    handleReviewBack
  }
}
