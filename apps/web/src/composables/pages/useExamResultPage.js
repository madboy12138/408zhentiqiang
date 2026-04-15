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
    const finalScoreReady = Boolean(
      session.finalScoreReady ?? (!hasActiveSubjectiveGrading.value && subjectiveStatusSummary.value.failed === 0)
    )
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
    const breakdown = scoreBreakdown.value
    if (!breakdown) return 'processing'
    if (breakdown.finalScoreReady) return 'graded'
    if (subjectiveStatusSummary.value.failed > 0) return 'failed'
    return 'processing'
  })

  const heroState = computed(() => {
    const breakdown = scoreBreakdown.value
    const session = result.value?.session
    if (!breakdown || !session) return null

    if (pageHeroMode.value === 'graded') {
      return {
        mode: 'graded',
        eyebrow: `${session.year} 年真题模考`,
        kicker: '本场模拟成绩已生成',
        title: '最终总分',
        status: '结果已更新',
        score: `${breakdown.finalTotalScore}`,
        total: `${breakdown.finalTotalPossible}`,
        description: '客观题与主观题成绩都已汇总完成，你可以继续查看各题表现与复盘内容。'
      }
    }

    if (pageHeroMode.value === 'failed') {
      return {
        mode: 'failed',
        eyebrow: `${session.year} 年真题模考`,
        kicker: '部分主观题暂未成功生成结果',
        title: '主观题结果尚未全部生成',
        status: `已有 ${subjectiveStatusSummary.value.failed} 题暂未完成`,
        description: '你可以先查看已经生成的结果，稍后再回来查看，或直接进入复盘查看详情。'
      }
    }

    return null
  })

  const heroMeta = computed(() => {
    const session = result.value?.session
    const breakdown = scoreBreakdown.value
    if (!session || !breakdown) return []

    return [
      { key: 'duration', label: '考试用时', value: `${Number(session.usedMinutes || 0)} 分钟` },
      { key: 'objective', label: '客观题', value: `${breakdown.objectiveAwardedScore}/${breakdown.objectiveTotalScore}` }
    ]
  })

  const durationSummaryText = computed(() => {
    const session = result.value?.session
    if (!session?.durationMinutes || !session?.standardDurationMinutes) return ''
    const reasonSummary = String(session?.durationSnapshot?.reasonSummary || '').trim()
    const baseText = `本场训练时长 ${session.durationMinutes} 分钟，标准时长 ${session.standardDurationMinutes} 分钟。`
    return reasonSummary ? `${baseText}${reasonSummary}` : baseText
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
    if (!scoreBreakdown.value) return '主观题结果会在这里逐步汇总。'
    const { graded, pending, processing, failed } = subjectiveStatusSummary.value
    if (pageHeroMode.value === 'graded') return '主观题结果已全部生成，可以继续查看各题反馈与复盘内容。'
    if (failed > 0) return `已生成 ${graded} 题结果，另有 ${failed} 题暂未完成。`
    if (processing > 0 || pending > 0) return `已生成 ${graded} 题结果，剩余题目会随页面持续更新。`
    return '主观题结果会在这里逐步汇总。'
  })

  function buildDiagnosisTag(item, ratio) {
    const summary = String(item?.gradingSummary || '').trim()
    if (item?.gradingStatus === 'processing') return { text: '批改中', tone: 'info' }
    if (item?.gradingStatus === 'pending') return { text: '等待中', tone: 'neutral' }
    if (item?.gradingStatus === 'failed') return { text: '暂未生成', tone: 'danger' }

    const extracted = pickShortSummaryPhrase(summary)
    if (ratio >= 0.8) return { text: extracted || '整体稳定', tone: 'success' }
    if (ratio >= 0.5) return { text: extracted || '仍可提升', tone: 'warning' }
    return { text: extracted || '建议回看', tone: 'danger' }
  }

  function buildArchiveSummary(item, ratio) {
    const summary = String(item?.gradingSummary || '').trim()
    const error = String(item?.gradingError || '').trim()
    const extracted = pickShortSummaryPhrase(summary)

    if (item?.gradingStatus === 'processing') return '系统正在整理本题反馈。'
    if (item?.gradingStatus === 'pending') return '本题已进入队列，结果稍后更新。'
    if (item?.gradingStatus === 'failed') return error || '本题结果暂未成功生成。'
    if (extracted) return extracted
    if (ratio >= 0.8) return '关键得分点表现稳定。'
    if (ratio >= 0.5) return '主要思路已覆盖，仍有遗漏。'
    return '本题失分较多，建议优先复盘。'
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
          statusText = '等待批改'
          hint = '等待批改'
        } else if (gradingStatus === 'processing') {
          tone = 'subjective-processing'
          variant = 'processing'
          statusText = '批改中'
          hint = '正在生成本题结果'
        } else if (gradingStatus === 'failed') {
          tone = 'subjective-failed'
          variant = 'failed'
          statusText = '结果暂未生成'
          hint = item?.gradingSummary || '可稍后再查看，或进入复盘查看详情。'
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
          summary: item?.gradingSummary || item?.gradingError || '主观题判分结果将在这里显示。',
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
      retryOcrErrorText.value = error?.message || '重新识别作答图片失败，请稍后重试'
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
    wrongObjectiveCount,
    loadResult
  }
}
