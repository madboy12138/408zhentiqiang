import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useExamEventStream } from '../useExamEventStream'
import { buildResultCell } from '../../question-types/registry'
import { normalizeExamCode } from '../../router/examRouteContext'
import {
  buildMockExamLandingLocation,
  buildMockExamReviewLocation,
  resolveMockExamContextYear
} from '../../router/mockExamRouteContext'
import { navigateBackOrReplace } from '../../router/backNavigation'
import { retryExamSubjectiveAnswerOcr } from '../../repositories/examRepository'
import { useExamResultStore } from '../../stores/useExamResultStore'

export function useExamResultPage(sessionIdRef) {
  const route = useRoute()
  const router = useRouter()
  const { loading, errorText, result, load } = useExamResultStore()
  const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
  const retryingOcrByUid = ref({})
  const retryOcrErrorText = ref('')
  const resultStream = useExamEventStream({
    onEvent(eventName, payload) {
      if (eventName === 'ping') return
      if (String(payload?.examCode || '') !== String(selectedExamCode.value || '')) return
      if (Number(payload?.sessionId || 0) !== Number(sessionIdRef.value)) return
      scheduleResultReload()
    }
  })
  let resultReloadTimer = null
  let resultRetryTimer = null

  const subjectiveStatusSummary = computed(() => {
    const summary = result.value?.summary || {}
    return {
      pending: Number(summary.subjectiveQueuedCount ?? 0),
      processing: Number(summary.subjectiveProcessingCount ?? 0),
      failed: Number(summary.subjectiveFailedCount ?? 0),
      graded: Number(summary.subjectiveGradedCount ?? 0)
    }
  })

  const hasActiveSubjectiveGrading = computed(
    () => subjectiveStatusSummary.value.pending > 0 || subjectiveStatusSummary.value.processing > 0
  )

  const scoreBreakdown = computed(() => {
    const session = result.value?.session
    if (!session) return null

    const subjectiveItems = Array.isArray(result.value?.subjectiveItems) ? result.value.subjectiveItems : []
    const subjectiveAwardedScore = subjectiveItems.reduce((sum, item) => sum + Number(item?.scoreAwarded ?? 0), 0)
    const subjectiveTotalScore = subjectiveItems.reduce((sum, item) => sum + Number(item?.score ?? 0), 0)
    const finalScoreReady = session.resultState === 'finalized'
    const finalTotalScore = finalScoreReady
      ? Number(session.finalTotalScore ?? (session.objectiveScore + subjectiveAwardedScore))
      : null
    const finalTotalPossible = finalScoreReady
      ? Number(session.finalTotalPossible ?? (session.objectiveTotalScore + subjectiveTotalScore))
      : Number(session.objectiveTotalScore + subjectiveTotalScore)

    return {
      objectiveAwardedScore: Number(session.objectiveScore ?? 0),
      objectiveTotalScore: Number(session.objectiveTotalScore ?? 0),
      subjectiveAwardedScore,
      subjectiveTotalScore,
      finalScoreReady,
      finalTotalScore,
      finalTotalPossible
    }
  })

  const pageHeroMode = computed(() => {
    const resultState = String(result.value?.session?.resultState || '')
    if (resultState === 'finalized') return 'graded'
    if (resultState === 'grading_failed') return 'failed'
    return 'processing'
  })

  // 用户是否真的作答过任何一题。客观题看 selectedOption，主观题看文本或图片附件。
  const hasAnyAnswer = computed(() => {
    const objectiveItems = result.value?.objectiveItems || []
    const subjectiveItems = result.value?.subjectiveItems || []
    const objectiveAnswered = objectiveItems.some((item) => Boolean(String(item?.selectedOption || '').trim()))
    if (objectiveAnswered) return true
    return subjectiveItems.some((item) => {
      if (String(item?.subjectiveAnswer || '').trim()) return true
      return Boolean(item?.subjectiveAnswerAttachment?.url)
    })
  })

  const heroState = computed(() => {
    const breakdown = scoreBreakdown.value
    const session = result.value?.session
    if (!breakdown || !session) return null

    if (pageHeroMode.value === 'graded') {
      return {
        mode: 'graded',
        eyebrow: `${session.year} 年真题模考`,
        kicker: '已出分',
        title: '总分',
        status: '已出分',
        score: `${breakdown.finalTotalScore}`,
        total: `${breakdown.finalTotalPossible}`,
        description: '查看结果与复盘。'
      }
    }

    if (pageHeroMode.value === 'failed') {
      return {
        mode: 'failed',
        eyebrow: `${session.year} 年真题模考`,
        kicker: '主观题未出齐',
        title: '结果未齐',
        status: `已完成 ${subjectiveStatusSummary.value.graded} 题`,
        description: '先看已出分。'
      }
    }

    return null
  })

  const heroMeta = computed(() => {
    const session = result.value?.session
    const breakdown = scoreBreakdown.value
    if (!session || !breakdown) return []

    return [
      { key: 'duration', label: '用时', value: `${Number(session.usedMinutes || 0)} 分钟` },
      { key: 'objective', label: '客观题', value: `${breakdown.objectiveAwardedScore}/${breakdown.objectiveTotalScore}` }
    ]
  })

  const durationSummaryText = computed(() => {
    const session = result.value?.session
    if (!session?.durationMinutes || !session?.standardDurationMinutes) return ''
    return `用时 ${session.durationMinutes} 分钟，标准 ${session.standardDurationMinutes} 分钟。`
  })

  const ringDisplay = computed(() => {
    const breakdown = scoreBreakdown.value
    if (!breakdown?.finalScoreReady) return null

    const total = Math.max(Number(breakdown.finalTotalScore || 0), 0)
    const objective = Math.max(Number(breakdown.objectiveAwardedScore || 0), 0)
    const objectivePercent = total > 0 ? Math.round((objective / total) * 100) : 100
    return {
      mode: 'score',
      objectivePercent,
      objectiveLabel: `客观题 ${breakdown.objectiveAwardedScore} 分`,
      subjectiveLabel: `主观题 ${breakdown.subjectiveAwardedScore} 分`
    }
  })

  const objectiveRatio = computed(() => {
    const session = result.value?.session
    const total = Number(session?.objectiveTotalScore ?? 0)
    if (!total) return 0
    return Math.max(0, Math.min(100, Math.round((Number(session?.objectiveScore ?? 0) / total) * 100)))
  })

  function pickShortSummaryPhrase(summary = '') {
    return String(summary || '')
      .split(/[，。；：,.、]/)
      .map((part) => part.trim().replace(/^(本题|本问|学生|答案|作答)/, '').trim())
      .find((part) => part.length >= 2 && part.length <= 10)
  }

  const subjectiveOverviewText = computed(() => {
    if (!scoreBreakdown.value) return '主观题待出分。'
    const { graded, pending, processing, failed } = subjectiveStatusSummary.value
    if (pageHeroMode.value === 'graded') return '主观题已出分。'
    if (failed > 0) return `已出 ${graded} 题，${failed} 题未完成。`
    if (processing > 0 || pending > 0) return `已出 ${graded} 题，继续出分。`
    return '主观题待出分。'
  })

  function buildDiagnosisTag(item, ratio) {
    const summary = String(item?.gradingSummary || '').trim()
    if (item?.gradingStatus === 'processing') return { text: '批改中', tone: 'info' }
    if (item?.gradingStatus === 'pending') return { text: '待批改', tone: 'neutral' }
    if (item?.gradingStatus === 'failed') return { text: '未出分', tone: 'danger' }

    const extracted = pickShortSummaryPhrase(summary)
    if (ratio >= 0.8) return { text: extracted || '稳定', tone: 'success' }
    if (ratio >= 0.5) return { text: extracted || '可提升', tone: 'warning' }
    return { text: extracted || '先回看', tone: 'danger' }
  }

  function buildArchiveSummary(item, ratio) {
    const summary = String(item?.gradingSummary || '').trim()
    const extracted = pickShortSummaryPhrase(summary)

    if (item?.gradingStatus === 'processing') return '批改中'
    if (item?.gradingStatus === 'pending') return '待批改'
    // failed 状态下保持与 diagnosisTag 一致，避免在卡片下方暴露 gradingError 这种后端 code。
    if (item?.gradingStatus === 'failed') return '未出分'
    if (extracted) return extracted
    if (ratio >= 0.8) return '稳定'
    if (ratio >= 0.5) return '可提升'
    return '先回看'
  }

  const subjectCards = computed(() =>
    (result.value?.sections || []).map((section) => ({
      ...section,
      progress: section.total ? Math.round((section.correct / section.total) * 100) : 0
    }))
  )

  const objectiveResultCells = computed(() => {
    const objectiveSource = result.value?.objectiveItems?.length ? result.value.objectiveItems : result.value?.wrongItems || []
    return [...objectiveSource]
      .map((item) => ({ ...item, ...buildResultCell(item) }))
      .sort((left, right) => left.questionId - right.questionId)
  })

  const wrongObjectiveCount = computed(() =>
    objectiveResultCells.value.filter((item) => item.section === 'objective' && item.tone !== 'correct').length
  )
  const shouldShowSecondaryReviewEntry = computed(() => wrongObjectiveCount.value > 0)

  const objectiveLegendItems = [
    { tone: 'correct', label: '正确' },
    { tone: 'wrong', label: '错误' },
    { tone: 'unanswered', label: '未作答' }
  ]

  const contextYear = computed(() => {
    return resolveMockExamContextYear({
      sessionYear: result.value?.session?.year,
      routeYear: route.query.year
    })
  })

  const subjectiveHeatmapCards = computed(() =>
    (result.value?.subjectiveItems || [])
      .map((item) => {
        const gradingStatus = String(item?.gradingStatus || '')
        const scoreAwarded = Number(item?.scoreAwarded ?? 0)
        const totalScore = Number(item?.score ?? 0)
        const ratio = totalScore > 0 ? scoreAwarded / totalScore : 0
        let tone = 'subjective-low'
        let statusText = totalScore > 0 ? `${scoreAwarded}/${totalScore}` : '已判分'
        let variant = 'graded'
        let hint = ''

        if (gradingStatus === 'pending') {
          tone = 'subjective-pending'
          variant = 'pending'
          statusText = '待批改'
          hint = '待批改'
        } else if (gradingStatus === 'processing') {
          tone = 'subjective-processing'
          variant = 'processing'
          statusText = '批改中'
          hint = '批改中'
        } else if (gradingStatus === 'failed') {
          tone = 'subjective-failed'
          variant = 'failed'
          statusText = '未出分'
          hint = item?.gradingSummary || '未出分'
        } else if (gradingStatus === 'graded') {
          tone = ratio >= 0.8 ? 'subjective-high' : ratio >= 0.5 ? 'subjective-mid' : 'subjective-low'
          variant = 'graded'
        }

        const diagnosis = buildDiagnosisTag(item, ratio)

        return {
          ...item,
          tone,
          variant,
          statusText,
          subjectBadge: item?.subjectLabel || '主观题',
          ratioPercent: Math.round(ratio * 100),
          diagnosisTag: diagnosis.text,
          diagnosisTone: diagnosis.tone,
          archiveSummary: buildArchiveSummary(item, ratio),
          summary: item?.gradingSummary || item?.gradingError || '主观题',
          canRetryOcr: item?.subjectiveAnswerMode === 'image' && item?.subjectiveOcrStatus === 'failed',
          hint
        }
      })
      .sort((left, right) => left.questionId - right.questionId)
  )

  function startReview(scope, questionUid = '') {
    if (!result.value?.session?.id) return
    router.push(
      buildMockExamReviewLocation(result.value.session.id, {
        scope,
        from: 'result',
        year: contextYear.value,
        examCode: selectedExamCode.value,
        questionUid
      })
    )
  }

  function goBackToMockExam() {
    navigateBackOrReplace(router, buildMockExamLandingLocation(contextYear.value, selectedExamCode.value))
  }

  function isRetryingSubjectiveOcr(questionUid) {
    return Boolean(retryingOcrByUid.value[questionUid])
  }

  async function retrySubjectiveOcr(item) {
    const sessionId = Number(result.value?.session?.id || 0)
    const questionUid = String(item?.questionUid || '')
    if (!sessionId || !questionUid || isRetryingSubjectiveOcr(questionUid)) return

    retryOcrErrorText.value = ''
    retryingOcrByUid.value = {
      ...retryingOcrByUid.value,
      [questionUid]: true
    }
    try {
      await retryExamSubjectiveAnswerOcr(sessionId, questionUid, selectedExamCode.value)
      await loadResult()
    } catch (error) {
      retryOcrErrorText.value = error?.message || '重新识别失败，请重试'
    } finally {
      retryingOcrByUid.value = {
        ...retryingOcrByUid.value,
        [questionUid]: false
      }
    }
  }

  async function loadResult() {
    try {
      await load(sessionIdRef.value, selectedExamCode.value)
    } catch {
      scheduleResultRetry()
    }
  }

  function clearResultReloadTimer() {
    if (!resultReloadTimer) return
    window.clearTimeout(resultReloadTimer)
    resultReloadTimer = null
  }

  function clearResultRetryTimer() {
    if (!resultRetryTimer) return
    window.clearTimeout(resultRetryTimer)
    resultRetryTimer = null
  }

  function scheduleResultReload() {
    clearResultReloadTimer()
    resultReloadTimer = window.setTimeout(() => {
      void loadResult()
    }, 160)
  }

  function scheduleResultRetry() {
    clearResultRetryTimer()
    if (!errorText.value) return
    resultRetryTimer = window.setTimeout(() => {
      void loadResult()
    }, 5000)
  }

  watch(
    () => [sessionIdRef.value, selectedExamCode.value],
    () => {
      void loadResult()
    },
    { immediate: true }
  )

  watch(
    () => [sessionIdRef.value, selectedExamCode.value, hasActiveSubjectiveGrading.value],
    ([sessionId, examCode, active]) => {
      if (active && sessionIdRef.value > 0 && examCode) {
        void resultStream.connect({
          channel: 'session_result',
          examCode,
          sessionId: Number(sessionId || 0)
        })
        return
      }
      resultStream.disconnect()
    },
    { immediate: true }
  )

  watch(
    () => Boolean(errorText.value),
    (hasError) => {
      if (hasError) {
        scheduleResultRetry()
        return
      }
      clearResultRetryTimer()
    },
    { immediate: true }
  )

  onBeforeUnmount(() => {
    resultStream.disconnect()
    clearResultReloadTimer()
    clearResultRetryTimer()
  })

  return {
    errorText,
    hasActiveSubjectiveGrading,
    hasAnyAnswer,
    heroMeta,
    heroState,
    loading,
    objectiveLegendItems,
    objectiveRatio,
    objectiveResultCells,
    pageHeroMode,
    result,
    ringDisplay,
    retryOcrErrorText,
    retrySubjectiveOcr,
    subjectCards,
    subjectiveStatusSummary,
    subjectiveHeatmapCards,
    subjectiveOverviewText,
    isRetryingSubjectiveOcr,
    durationSummaryText,
    startReview,
    goBackToMockExam,
    shouldShowSecondaryReviewEntry,
    wrongObjectiveCount,
    loadResult
  }
}
