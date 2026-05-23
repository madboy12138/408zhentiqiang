import { computed, unref } from 'vue'

function normalizeYears(items) {
  return [...new Set((Array.isArray(items) ? items : []).map((item) => Number(item)).filter((item) => item > 0))]
}

function formatPercent(value) {
  const numeric = Number(value || 0)
  if (!Number.isFinite(numeric)) return '--'
  return Number.isInteger(numeric) ? `${numeric}` : numeric.toFixed(1).replace(/\.0$/, '')
}

export function useMockExamGlobalOverview({
  examStatsPayload,
  overviewStatsPayload,
  questionYears
} = {}) {
  const hasExamStats = computed(() => Boolean(unref(examStatsPayload)))
  const hasOverviewStats = computed(() => Boolean(unref(overviewStatsPayload)))

  const totalYearCount = computed(() => normalizeYears(unref(questionYears)).length)
  const coveredYearCount = computed(() => {
    const years = Array.isArray(unref(examStatsPayload)?.years) ? unref(examStatsPayload).years : []
    return years.filter((year) => Number(year?.submittedCount || 0) > 0).length
  })

  const weakestSubject = computed(() => {
    const items = Array.isArray(unref(overviewStatsPayload)?.sections) ? unref(overviewStatsPayload).sections : []
    const candidates = items
      .filter((item) => Number(item?.objectiveSubmittedQuestions || 0) > 0)
      .sort((left, right) => {
        const rateGap = Number(left?.correctRate || 0) - Number(right?.correctRate || 0)
        if (rateGap !== 0) return rateGap
        return Number(right?.objectiveSubmittedQuestions || 0) - Number(left?.objectiveSubmittedQuestions || 0)
      })
    return candidates[0] || null
  })

  const globalOverviewPanel = computed(() => {
    const totalYears = totalYearCount.value
    const coveredYears = coveredYearCount.value
    const overview = unref(overviewStatsPayload)?.overview || null
    const weakest = weakestSubject.value

    return {
      title: '总览',
      isReady: hasExamStats.value || hasOverviewStats.value,
      progress: {
        label: '覆盖进度',
        value: hasExamStats.value ? `${coveredYears} / ${totalYears} 套` : '-- / -- 套',
        hint: '已完成年份',
        percent: hasExamStats.value && totalYears > 0 ? Math.min(100, Math.round((coveredYears / totalYears) * 1000) / 10) : 0
      },
      diagnosis: weakest
        ? {
            label: '薄弱项',
            value: weakest.label || weakest.section || '暂无',
            detail: `正确率最低 (${formatPercent(weakest.correctRate)}%)，优先补强`
          }
        : {
            label: '薄弱项',
            value: '暂无',
            detail: '完成作答后生成'
          },
      accumulation: {
        label: '总题量',
        value: overview ? `${Number(overview.submittedQuestions || 0)} 题` : '--',
        objectiveText: `客观题 ${overview ? Number(overview.objectiveSubmittedQuestions || 0) : '--'}`,
        subjectiveText: `主观题 ${overview ? Number(overview.subjectiveSubmittedQuestions || 0) : '--'}`
      }
    }
  })

  return {
    globalOverviewPanel
  }
}
