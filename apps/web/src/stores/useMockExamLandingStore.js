import { ref } from 'vue'
import {
  createExamSession,
  fetchExamLandingData
} from '../repositories/examRepository'
import { useExamStatsStore } from './useExamStatsStore'

// 模考首页 store 有意保持轻量：路由跳转放在视图层，年份展示规则放在
// selectors，这里只负责远端数据状态和少量首页局部 UI 开关。

export function useMockExamLandingStore() {
  const examStatsStore = useExamStatsStore()
  const currentSessionLoading = ref(false)
  const historyLoading = ref(false)
  const historyHydratedOnce = ref(false)
  const currentSessionErrorText = ref('')
  const historyErrorText = ref('')
  const landingErrorText = ref('')
  const actionErrorText = ref('')
  const creating = ref(false)
  const currentSession = ref(null)
  const historyItems = ref([])
  const overviewStatsPayload = ref(null)
  const statsLoading = examStatsStore.loading
  const statsErrorText = examStatsStore.errorText
  const statsPayload = examStatsStore.statsPayload

  function resetLandingState() {
    currentSession.value = null
    historyItems.value = []
    historyHydratedOnce.value = false
    currentSessionErrorText.value = ''
    historyErrorText.value = ''
    landingErrorText.value = ''
    actionErrorText.value = ''
    overviewStatsPayload.value = null
    examStatsStore.reset()
  }

  async function loadLandingData(options = {}) {
    const examCode = String(options?.examCode || '').trim()
    currentSessionLoading.value = true
    historyLoading.value = true
    historyHydratedOnce.value = false
    currentSessionErrorText.value = ''
    historyErrorText.value = ''
    landingErrorText.value = ''

    try {
      const payload = await fetchExamLandingData(examCode)
      currentSession.value = payload.currentSession
      historyItems.value = payload.historyItems
      overviewStatsPayload.value = payload.overviewStats
      examStatsStore.applyPayload(payload.examStats, { examCode })
      return payload
    } catch (error) {
      const message = error?.message || '获取模考首页失败，请稍后重试'
      landingErrorText.value = message
      currentSessionErrorText.value = message
      historyErrorText.value = message
      examStatsStore.setError(message, { preservePayload: true })
      throw error
    } finally {
      historyHydratedOnce.value = true
      currentSessionLoading.value = false
      historyLoading.value = false
    }
  }

  async function startExam(year, examCode = '') {
    const normalizedYear = Number(year)
    const normalizedExamCode = String(examCode || '').trim()
    creating.value = true
    actionErrorText.value = ''

    try {
      const payload = await createExamSession({
        examCode: normalizedExamCode,
        year: normalizedYear
      })
      currentSession.value = payload.session
      await loadLandingData({ examCode: normalizedExamCode })
      return {
        sessionId: Number(payload.session?.id || 0),
        destination: 'session'
      }
    } catch (error) {
      // 后端保证同一时间只有一场进行中的模考。遇到冲突时应直接恢复那场考试，
      // 而不是把用户卡在一个无法继续的错误态里。
      if (error?.status === 409 && Number(error?.sessionId || 0) > 0) {
        await loadLandingData({ examCode: normalizedExamCode })
        if (error?.conflictReason === 'resume_session') {
          const conflictSession =
            currentSession.value?.id === Number(error.sessionId)
              ? currentSession.value
              : {
                  id: Number(error.sessionId),
                  year: normalizedYear,
                  usedMinutes: 0
                }
          return {
            sessionId: Number(error.sessionId),
            destination: 'resume_conflict',
            conflictSession
          }
        }
        return {
          sessionId: Number(error.sessionId),
          destination:
            error?.conflictReason === 'view_result'
              ? 'result'
              : error?.conflictReason === 'review_required'
                ? 'review'
                : 'session'
        }
      }

      actionErrorText.value = error?.message || '开始模拟考试失败，请稍后重试'
      return {
        sessionId: 0,
        destination: 'none'
      }
    } finally {
      creating.value = false
    }
  }

  return {
    currentSessionLoading,
    historyLoading,
    historyHydratedOnce,
    statsLoading,
    currentSessionErrorText,
    historyErrorText,
    statsErrorText,
    landingErrorText,
    actionErrorText,
    creating,
    currentSession,
    historyItems,
    statsPayload,
    overviewStatsPayload,
    resetLandingState,
    loadLandingData,
    startExam
  }
}
