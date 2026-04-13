import { computed, unref } from 'vue'
import {
  emptyOverall,
  formatDateTime,
  formatMinutesCompact,
  formatMinutesLong,
  formatScore,
  toneColor,
  trendTone
} from '../utils/mockExamLandingFormatters'
import {
  buildMockExamYearTaskState,
  isSubjectiveUpdatingSession
} from '../utils/mockExamLandingTaskStatus'

// 统一封装模考首页的展示推导规则。视图层保持声明式，
// 标签文案、推荐逻辑和兜底状态都在这里由原始数据派生出来。

export function useMockExamLandingSelectors({
  years,
  selectedYear,
  currentSession,
  historyItems,
  statsPayload,
  historyHydratedOnce,
  cachedHeroSnapshot
} = {}) {
  const sortedYears = computed(() =>
    [...(unref(years) || [])]
      .map((item) => Number(item))
      .filter((item) => Number.isFinite(item) && item > 0)
      .sort((a, b) => b - a)
  )

  const overall = computed(() => unref(statsPayload)?.overall || emptyOverall)

  const yearStatsMap = computed(() => {
    const map = new Map()
    for (const item of unref(statsPayload)?.years || []) {
      map.set(Number(item.year), item)
    }
    return map
  })
  const yearTaskState = computed(() =>
    buildMockExamYearTaskState(unref(historyItems), {
      activeSessionId: Number(unref(currentSession)?.id || 0)
    })
  )

  const analyticsReady = computed(() => Boolean(unref(statsPayload)))
  function progressPercentForYear(year, stats) {
    // 即使某一年还没有历史记录，也保留一个最小进度环，
    // 避免左侧年份导航在首场考试前显得完全塌掉。
    const attempts = Number(stats?.attemptCount || 0)
    const session = unref(currentSession)
    const isCurrentYearActive = session?.id && Number(session.year) === Number(year)

    if ((!stats || attempts <= 0) && !isCurrentYearActive) return 4
    if ((!stats || attempts <= 0) && isCurrentYearActive) return 24

    let percent = Math.min(100, 34 + attempts * 28)
    if (isCurrentYearActive) percent = Math.min(96, percent + 10)
    return percent
  }

  function scoreRingPercentForYear(year, stats) {
    const latestScore = Number(stats?.latestObjectiveScore || 0)
    const latestTotal = Number(stats?.latestObjectiveTotalScore || 0)

    if (latestTotal > 0) {
      return Math.max(8, Math.min(100, (latestScore / latestTotal) * 100))
    }

    return progressPercentForYear(year, stats)
  }

  function statusForYear(year) {
    const session = unref(currentSession)
    const numericYear = Number(year)

    if (session?.id && Number(session.year) === numericYear) {
      return { label: '继续作答', tone: 'active' }
    }
    if (yearTaskState.value.updatingCandidateIdByYear.has(numericYear)) {
      return { label: '结果生成中', tone: 'processing' }
    }
    if (yearTaskState.value.reviewCandidateIdByYear.has(numericYear)) {
      return { label: '可复盘', tone: 'review' }
    }
    return null
  }

  const yearCards = computed(() =>
    sortedYears.value.map((year) => {
      const stats = yearStatsMap.value.get(Number(year)) || null
      const hasAttemptHistory = Number(stats?.attemptCount || 0) > 0
      const status = statusForYear(year)

      return {
        year,
        stats,
        status,
        attemptText: hasAttemptHistory ? `${stats.attemptCount} 场模拟` : '尚未建立基线',
        mainScore: hasAttemptHistory ? formatScore(stats.latestObjectiveScore, stats.latestObjectiveTotalScore) : '--',
        averageScore: hasAttemptHistory ? `${stats.averageObjectiveScore}` : '--',
        bestScore: hasAttemptHistory ? formatScore(stats.bestObjectiveScore, stats.bestObjectiveTotalScore) : '--',
        latestTimeText: hasAttemptHistory && stats?.latestSubmittedAt ? formatDateTime(stats.latestSubmittedAt) : '暂无记录',
        scoreRingPercent: scoreRingPercentForYear(year, stats),
        scoreRingLabel: hasAttemptHistory ? `${stats.latestObjectiveScore}` : '--',
        ringColor: toneColor(status?.tone || 'idle')
      }
    })
  )

  const weakestYear = computed(() => {
    const items = yearCards.value.filter((item) => Number(item.stats?.attemptCount || 0) > 0)
    return items.length
      ? [...items].sort((a, b) => (a.stats?.averageObjectiveScore || 0) - (b.stats?.averageObjectiveScore || 0))[0]
      : null
  })

  const recommendation = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    // 推荐顺序固定为：先完成未结束考试，再补最弱年份，再建立未做年份基线，
    // 最后才回到当前手动选中的主线年份。
    if (session?.id) {
      return {
        title: `优先完成 ${session.year} 年这场考试`,
        reason: '这场考试仍在进行中，先收口这一年，再看新的节奏安排。',
        action: 'resume',
        year: session.year
      }
    }
    if (weakestYear.value?.stats) {
      const gap = Math.max(overall.value.averageObjectiveScore - weakestYear.value.stats.averageObjectiveScore, 0).toFixed(1)
      return {
        title: `${weakestYear.value.year} 年是当前优先补强点`,
        reason: `${weakestYear.value.year} 年均分比整体均分低 ${gap} 分，适合先集中补这一年。`,
        action: 'start',
        year: weakestYear.value.year
      }
    }
    const unstarted = yearCards.value.find((item) => Number(item.stats?.attemptCount || 0) <= 0)
    if (unstarted) {
      return {
        title: `先建立 ${unstarted.year} 年基线`,
        reason: '这一年还没有完整记录，先做首轮，后面年份节奏才更清楚。',
        action: 'start',
        year: unstarted.year
      }
    }
    return {
      title: `继续推进 ${currentSelectedYear} 年主线`,
      reason: '当前没有未完成考试，也没有明显掉队年份，可以按当前主线继续整卷练习。',
      action: 'start',
      year: currentSelectedYear
    }
  })

  const selectedYearCard = computed(() => {
    const exact = yearCards.value.find((item) => Number(item.year) === Number(unref(selectedYear)))
    return exact || yearCards.value[0] || null
  })

  const selectedYearStats = computed(() => selectedYearCard.value?.stats || null)
  const selectedYearDurationRecommendation = computed(() => selectedYearStats.value?.durationRecommendation || null)

  function currentYearRows() {
    const year = Number(unref(selectedYear) || 0)
    return [...(yearTaskState.value.rowsByYear.get(year) || [])]
  }

  const selectedYearUpdatingSession = computed(() => {
    const updatingCandidateId = Number(yearTaskState.value.updatingCandidateIdByYear.get(Number(unref(selectedYear) || 0)) || 0)
    return currentYearRows().find((item) => Number(item.id) === updatingCandidateId) || null
  })

  const selectedYearReviewSession = computed(() => {
    const reviewCandidateId = Number(yearTaskState.value.reviewCandidateIdByYear.get(Number(unref(selectedYear) || 0)) || 0)
    return currentYearRows().find((item) => Number(item.id) === reviewCandidateId) || null
  })

  const selectedYearHistoryRows = computed(() => {
    return currentYearRows()
      .filter((item) => item.status !== 'in_progress')
      .filter((item) => !isSubjectiveUpdatingSession(item))
      .filter((item) => Boolean(item.hasReviewed))
      .map((item) => ({
        ...item,
        displayDescription: `交卷时间：${formatDateTime(item.submittedAt || item.startedAt)}`,
        durationText:
          item.durationMinutes && item.standardDurationMinutes
            ? `训练时长：${item.durationMinutes} 分钟 / 标准 ${item.standardDurationMinutes} 分钟`
            : '',
        durationReasonSummary: String(item.durationSnapshot?.reasonSummary || ''),
        resultActionLabel: '查看报告',
        reviewActionLabel: '重新复盘'
      }))
      .slice(0, 6)
  })

  const selectedYearSummary = computed(() => {
    const session = unref(currentSession)
    const year = selectedYearCard.value?.year || Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === Number(year)) {
      return `本卷已作答 ${formatMinutesLong(session.usedMinutes)}，建议优先完成本场模考。`
    }
    if (heroFallbackSnapshot.value?.summaryText) {
      return heroFallbackSnapshot.value.summaryText
    }
    if (!heroActionResolved.value) {
      return ''
    }
    if (selectedYearUpdatingSession.value) {
      return '主观题结果生成中，稍后可直接进入复盘。'
    }
    if (selectedYearReviewSession.value) {
      return '本场结果已归档，可以直接进入复盘查看逐题反馈。'
    }
    if (!selectedYearDurationRecommendation.value) {
      return `${year} 年还没有模考记录，建议先完成首场，建立能力基线。`
    }
    return selectedYearDurationRecommendation.value.reasonSummary || `${year} 年可以按当前推荐时长继续训练。`
  })

  function buildRecommendationDetail(recommendation) {
    const performanceLevel = String(recommendation?.snapshot?.performanceLevel || '')
    if (performanceLevel === 'weak') return '上一轮表现偏低，本轮小幅放宽时间'
    if (performanceLevel === 'strong') return '上一轮表现突出，本轮继续轻压时'
    return recommendation?.reasonSummary || '完成首轮后开始沉淀'
  }

  const selectedYearFocusFacts = computed(() => [
    {
      label: '当前状态',
      value: selectedYearCard.value?.status?.label || '无待办',
      detail: selectedYearCard.value?.status ? '当前年份存在待处理任务' : '当前年份可以自由查看历史或开启新卷'
    },
    {
      label: '推荐时长',
      value: selectedYearDurationRecommendation.value
        ? `${selectedYearDurationRecommendation.value.recommendedDurationMinutes} 分钟`
        : '--',
      detail: selectedYearDurationRecommendation.value
        ? `标准 ${selectedYearDurationRecommendation.value.standardDurationMinutes} 分钟`
        : '等待推荐结果'
    },
    {
      label: '训练轮次',
      value: selectedYearDurationRecommendation.value?.snapshot?.roundNo
        ? `第 ${selectedYearDurationRecommendation.value.snapshot.roundNo} 轮`
        : '--',
      detail: buildRecommendationDetail(selectedYearDurationRecommendation.value)
    }
  ])

  const primaryActionLabel = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === currentSelectedYear) {
      return '继续考试'
    }
    return `开始 ${currentSelectedYear} 年模考`
  })

  const heroFallbackSnapshot = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === currentSelectedYear) return null
    if (Boolean(unref(historyHydratedOnce))) return null

    const snapshot = unref(cachedHeroSnapshot)
    if (!snapshot) return null
    if (Number(snapshot.year || 0) !== currentSelectedYear) return null
    return snapshot
  })

  const heroActionResolved = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === currentSelectedYear) {
      return true
    }

    if (heroFallbackSnapshot.value) {
      return true
    }

    return Boolean(unref(historyHydratedOnce))
  })

  const heroBannerActionMode = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === currentSelectedYear) {
      return 'resume'
    }
    if (heroFallbackSnapshot.value?.actionMode) {
      return heroFallbackSnapshot.value.actionMode
    }
    if (!heroActionResolved.value) {
      return 'pending'
    }
    if (selectedYearUpdatingSession.value) {
      return 'view_result'
    }
    if (selectedYearReviewSession.value) {
      return 'review'
    }
    return 'start'
  })

  const heroBannerText = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === currentSelectedYear) {
      return `${currentSelectedYear} 年模考仍在进行中。先把这一场收口，再看下一步。`
    }
    if (heroFallbackSnapshot.value?.bannerText) {
      return heroFallbackSnapshot.value.bannerText
    }
    if (!heroActionResolved.value) {
      return ''
    }
    if (selectedYearUpdatingSession.value) {
      return '结果生成中，稍后回来查看最新批注。'
    }
    if (selectedYearReviewSession.value) {
      return '本场结果已归档，建议立即进入复盘查看逐题反馈。'
    }
    if (session?.id) {
      return `还有一场 ${session.year} 年模考未完成，建议先收口，再开启新卷。`
    }
    if (selectedYearDurationRecommendation.value) {
      const recommendation = selectedYearDurationRecommendation.value
      return `本轮推荐 ${recommendation.recommendedDurationMinutes} 分钟，标准 ${recommendation.standardDurationMinutes} 分钟。${recommendation.reasonSummary}`
    }
    return `${currentSelectedYear} 年尚无模考记录。现在开始，先建立这一年的能力基线。`
  })

  const heroBannerActionLabel = computed(() => {
    if (heroBannerActionMode.value === 'resume') return '继续当前模考'
    if (heroBannerActionMode.value === 'view_result') return '查看最新结果'
    if (heroBannerActionMode.value === 'review') return '进入复盘'
    return primaryActionLabel.value
  })

  const launchChecklist = ['动态训练时长', '答题自动保存', '支持中断恢复', '交卷后查看报告']

  const selectedYearMetrics = computed(() => {
    if (Number(selectedYearStats.value?.attemptCount || 0) <= 0) {
      return [
        { label: '本年均分', value: '--', detail: '完成本年首场模考后生成', chip: 'AVERAGE', tone: 'flat' },
        { label: '本年最高分', value: '--', detail: '本年成绩峰值会显示在这里', chip: 'TOP', tone: 'flat' },
        { label: '本年耗时均值', value: '--', detail: '完成交卷后开始统计用时', chip: 'PACE', tone: 'flat' },
        { label: '本年正确率', value: '--', detail: '本年客观题正确率将在这里更新', chip: 'ACCURACY', tone: 'flat' }
      ]
    }

    return [
      {
        label: '本年均分',
        value: `${selectedYearStats.value.averageObjectiveScore}`,
        detail: `已完成 ${selectedYearStats.value.attemptCount} 场模考`,
        chip: 'AVERAGE',
        tone: trendTone(selectedYearStats.value.trendDelta)
      },
      {
        label: '本年最高分',
        value: formatScore(selectedYearStats.value.bestObjectiveScore, selectedYearStats.value.bestObjectiveTotalScore),
        detail: selectedYearStats.value.latestSubmittedAt
          ? `最近交卷 ${selectedYearCard.value.latestTimeText}`
          : '完成首场后生成本年最高分',
        chip: 'TOP',
        tone: 'up'
      },
      {
        label: '本年耗时均值',
        value: formatMinutesCompact(selectedYearStats.value.averageDurationMinutes),
        detail: `平均耗时 ${formatMinutesLong(selectedYearStats.value.averageDurationMinutes)}`,
        chip: 'PACE',
        tone: trendTone(selectedYearStats.value.trendDelta)
      },
      {
        label: '本年正确率',
        value: `${selectedYearStats.value.averageObjectiveAccuracy}%`,
        detail: `最近成绩 ${formatScore(selectedYearStats.value.latestObjectiveScore, selectedYearStats.value.latestObjectiveTotalScore)}`,
        chip: 'ACCURACY',
        tone: selectedYearStats.value.latestStatus === 'expired' ? 'down' : 'flat'
      }
    ]
  })

  const dashboardStats = computed(() => selectedYearMetrics.value)

  return {
    sortedYears,
    overall,
    yearStatsMap,
    analyticsReady,
    yearCards,
    recommendation,
    selectedYearCard,
    selectedYearStats,
    selectedYearHistoryRows,
    selectedYearSummary,
    selectedYearFocusFacts,
    heroActionResolved,
    heroFallbackSnapshot,
    heroBannerText,
    heroBannerActionLabel,
    heroBannerActionMode,
    selectedYearUpdatingSession,
    selectedYearReviewSession,
    selectedYearMetrics,
    dashboardStats,
    primaryActionLabel,
    launchChecklist
  }
}
