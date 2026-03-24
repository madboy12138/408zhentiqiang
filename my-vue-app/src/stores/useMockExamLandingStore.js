import { ref } from 'vue'
import {
  createExamSession,
  fetchCurrentExamSession,
  fetchExamHistory
} from '../repositories/examRepository'
import { useExamStatsStore } from './useExamStatsStore'

// 模考首页 store 有意保持轻量：路由跳转放在视图层，年份展示规则放在
// selectors，这里只负责远端数据状态和少量首页局部 UI 开关。

export function useMockExamLandingStore() {
  const examStatsStore = useExamStatsStore()
  const currentSessionLoading = ref(false)
  const historyLoading = ref(false)
  const currentSessionErrorText = ref('')
  const historyErrorText = ref('')
  const actionErrorText = ref('')
  const creating = ref(false)
  const currentSession = ref(null)
  const historyItems = ref([])
  const activeRecordTab = ref('timeline')
  const showAllCrossYearHistory = ref(false)
  const statsLoading = examStatsStore.loading
  const statsErrorText = examStatsStore.errorText
  const statsPayload = examStatsStore.statsPayload

  function resetLandingState() {
    currentSession.value = null
    historyItems.value = []
    currentSessionErrorText.value = ''
    historyErrorText.value = ''
    actionErrorText.value = ''
    activeRecordTab.value = 'timeline'
    showAllCrossYearHistory.value = false
    examStatsStore.reset()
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

  async function loadStats(options = {}) {
    try {
      return await examStatsStore.load(options)
    } catch {
      return statsPayload.value
    }
  }

  async function loadLandingData(options = {}) {
    const { forceStats = false } = options
    // 先拿到可恢复的进行中考试，让主按钮尽快稳定下来；
    // 历史记录和统计数据再并行补齐首页其余区域。
    await loadCurrentSession()
    await Promise.allSettled([loadHistory(), loadStats({ force: forceStats })])
  }

  async function startExam(year) {
    const normalizedYear = Number(year)
    creating.value = true
    actionErrorText.value = ''

    try {
      const payload = await createExamSession({
        year: normalizedYear,
        durationMinutes: 180
      })
      currentSession.value = payload.session
      await loadLandingData()
      return Number(payload.session?.id || 0)
    } catch (error) {
      // 后端保证同一时间只有一场进行中的模考。遇到冲突时应直接恢复那场考试，
      // 而不是把用户卡在一个无法继续的错误态里。
      if (error?.status === 409 && Number(error?.sessionId || 0) > 0) {
        await loadLandingData()
        return Number(error.sessionId)
      }

      actionErrorText.value = error?.message || '开始模拟考试失败，请稍后重试'
      return 0
    } finally {
      creating.value = false
    }
  }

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
    activeRecordTab,
    showAllCrossYearHistory,
    resetLandingState,
    loadCurrentSession,
    loadHistory,
    loadStats,
    loadLandingData,
    startExam
  }
}
