import { computed, unref } from 'vue'
import { learningSubjectConfig } from '../constants/subjectConfig'

const subjectNameMap = Object.fromEntries(learningSubjectConfig.map((item) => [item.key, item.name]))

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
    return years.length
  })

  const weakestSubject = computed(() => {
    const items = Array.isArray(unref(overviewStatsPayload)?.subjects) ? unref(overviewStatsPayload).subjects : []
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
      title: '全局刷卷总览 (Global Overview)',
      isReady: hasExamStats.value || hasOverviewStats.value,
      progress: {
        label: '历年覆盖进度',
        value: hasExamStats.value ? `${coveredYears} / ${totalYears} 套` : '-- / -- 套',
        hint: '已通关历年卷',
        percent: hasExamStats.value && totalYears > 0 ? Math.min(100, Math.round((coveredYears / totalYears) * 1000) / 10) : 0
      },
      diagnosis: weakest
        ? {
            label: '全局薄弱诊断',
            value: weakest.label || subjectNameMap[weakest.subject] || '待建立样本',
            detail: `综合正确率垫底 (${formatPercent(weakest.correctRate)}%)，建议专项攻克`
          }
        : {
            label: '全局薄弱诊断',
            value: '待建立样本',
            detail: '完成一些专项或题库作答后生成诊断'
          },
      accumulation: {
        label: '总练习题量',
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
