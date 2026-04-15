import { computed, unref } from 'vue'
import {
  emptyOverall,
  formatDateTime,
  formatMinutesCompact,
  formatMinutesLong,
  formatScore,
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
  function scorePercent(score, total) {
    const numericTotal = Number(total || 0)
    if (!numericTotal) return 0
    return Math.round((Number(score || 0) / numericTotal) * 100)
  }

  function buildYearStateSummary({ year, status, hasAttemptHistory, latestTimeText, stats, isWeakSpot }) {
    if (status?.tone === 'active') return '继续当前模考'
    if (status?.tone === 'processing') return '主观题批改中'
    if (status?.tone === 'review') return '本场结果待复盘'
    if (!hasAttemptHistory) return `${year} 年首轮待开始`
    if (isWeakSpot) return `${year} 年优先补强`
    return `最近更新 ${latestTimeText}`
  }

  function buildYearNavDisplay({ status, hasAttemptHistory, stats }) {
    if (status?.tone === 'active') {
      return { label: '进行中', tone: 'active', variant: 'text' }
    }
    if (status?.tone === 'processing') {
      return { label: '批改中', tone: 'processing', variant: 'text' }
    }
    if (status?.tone === 'review') {
      return { label: '待复盘', tone: 'review', variant: 'pill' }
    }
    if (!hasAttemptHistory) {
      return { label: '未开始', tone: 'idle', variant: 'text' }
    }
    return { label: `${Number(stats?.attemptCount || 0)} 场`, tone: 'neutral', variant: 'text' }
  }

  function buildYearMetaText({ status, hasAttemptHistory, latestTimeText }) {
    if (status?.tone === 'active') return '当前考试进行中'
    if (status?.tone === 'processing') return '主观题批改完成后可查看结果'
    if (status?.tone === 'review') return '结果已生成，建议尽快复盘'
    if (!hasAttemptHistory) return '首轮待开始'
    return `最近更新 ${latestTimeText}`
  }

  function buildStatusFactDetail(status) {
    if (status?.tone === 'active') return '当前有未完成考试'
    if (status?.tone === 'processing') return '主观题正在批改，结果生成后可查看'
    if (status?.tone === 'review') return '当前有一场结果待复盘'
    return '可以直接开启新卷'
  }

  function buildHistoryInsight(item) {
    const hasFinalScore = Boolean(item?.finalScoreReady) && Number(item?.finalTotalPossible || 0) > 0
    const finalPercent = hasFinalScore ? scorePercent(item.finalTotalScore, item.finalTotalPossible) : 0
    const objectivePercent = scorePercent(item?.objectiveScore, item?.objectiveTotalScore)
    const overtime = Number(item?.standardDurationMinutes || 0) > 0 && Number(item?.usedMinutes || 0) > Number(item?.standardDurationMinutes || 0)

    if (hasFinalScore && finalPercent >= 75) return '本轮发挥稳定，适合继续保持整卷节奏。'
    if (hasFinalScore && finalPercent <= 40) return '本轮成绩偏低，建议先回看错题和主观题反馈。'
    if (objectivePercent >= 70) return '客观题状态较稳，可以把注意力放到失分点复盘上。'
    if (overtime) return '本轮用时偏长，复盘时优先看卡顿题型。'
    return '本轮记录已归档，可以回看本次节奏和失分分布。'
  }

  function buildHistoryTags(item) {
    const tags = []
    const roundNo = Number(item?.roundNo || item?.durationSnapshot?.roundNo || 0)
    const standardDurationMinutes = Number(item?.standardDurationMinutes || 0)
    const usedMinutes = Number(item?.usedMinutes || 0)
    const subjectiveAnsweredCount = Number(item?.subjectiveAnsweredCount || 0)
    const subjectiveTotalCount = Number(item?.subjectiveTotalCount || 0)

    if (roundNo > 0) tags.push({ label: `第 ${roundNo} 轮`, tone: 'blue' })
    if (Boolean(item?.hasReviewed)) tags.push({ label: '已复盘', tone: 'violet' })
    if (standardDurationMinutes > 0 && usedMinutes > standardDurationMinutes) {
      tags.push({ label: '本轮超时', tone: 'orange' })
    }
    if (subjectiveTotalCount > 0 && subjectiveAnsweredCount < subjectiveTotalCount) {
      tags.push({ label: '主观题未答满', tone: 'orange' })
    }
    if (Boolean(item?.finalScoreReady) && Number(item?.finalTotalPossible || 0) > 0 && scorePercent(item.finalTotalScore, item.finalTotalPossible) >= 75) {
      tags.push({ label: '状态稳定', tone: 'emerald' })
    }
    return tags.slice(0, 2)
  }

  function buildAccuracyDetail(stats) {
    const accuracy = Number(stats?.averageObjectiveAccuracy || 0)
    if (accuracy <= 15) return '建议先回顾错题'
    if (accuracy <= 40) return '先稳住基础题'
    if (accuracy >= 70) return '状态稳定'
    return '继续拉稳节奏'
  }

  function buildTrendFeedback(stats, recommendation) {
    const attempts = Number(stats?.attemptCount || 0)
    if (attempts <= 0) {
      return {
        label: '趋势反馈',
        value: '待建立',
        detail: '完成首场后生成节奏反馈',
        chip: 'TREND',
        tone: 'flat'
      }
    }

    const delta = Number(stats?.trendDelta || 0)
    const accuracy = Number(stats?.averageObjectiveAccuracy || 0)
    const averageDurationMinutes = Number(stats?.averageDurationMinutes || 0)
    const standardDurationMinutes = Number(recommendation?.standardDurationMinutes || 0)
    const overtime = standardDurationMinutes > 0 && averageDurationMinutes > standardDurationMinutes

    if (delta >= 3 && accuracy >= 60) {
      return {
        label: '趋势反馈',
        value: '回升',
        detail: '最近状态回升，继续保持整卷节奏',
        chip: 'TREND',
        tone: 'up'
      }
    }

    if (delta <= -3 && accuracy <= 40) {
      return {
        label: '趋势反馈',
        value: '回落',
        detail: '最近分数回落，先回顾错题和基础题',
        chip: 'TREND',
        tone: 'down'
      }
    }

    if (overtime && accuracy <= 50) {
      return {
        label: '趋势反馈',
        value: '偏慢',
        detail: '用时偏长，建议先稳住基础题节奏',
        chip: 'TREND',
        tone: 'flat'
      }
    }

    if (accuracy >= 70) {
      return {
        label: '趋势反馈',
        value: '稳定',
        detail: '正确率稳定，可以继续压缩用时',
        chip: 'TREND',
        tone: 'up'
      }
    }

    return {
      label: '趋势反馈',
      value: '波动',
      detail: '分数仍在波动，建议先把节奏拉稳',
      chip: 'TREND',
      tone: 'flat'
    }
  }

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
  function statusForYear(year) {
    const session = unref(currentSession)
    const numericYear = Number(year)

    if (session?.id && Number(session.year) === numericYear) {
      return { label: '进行中', tone: 'active' }
    }
    if (yearTaskState.value.updatingCandidateIdByYear.has(numericYear)) {
      return { label: '批改中', tone: 'processing' }
    }
    if (yearTaskState.value.reviewCandidateIdByYear.has(numericYear)) {
      return { label: '待复盘', tone: 'review' }
    }
    return null
  }

  const weakestYearNumber = computed(() => {
    const items = sortedYears.value
      .map((year) => ({
        year,
        stats: yearStatsMap.value.get(Number(year)) || null
      }))
      .filter((item) => Number(item.stats?.attemptCount || 0) > 0)

    if (!items.length) return 0
    return Number(
      [...items].sort((a, b) => (a.stats?.averageObjectiveScore || 0) - (b.stats?.averageObjectiveScore || 0))[0]?.year || 0
    )
  })

  const yearCards = computed(() =>
    sortedYears.value.map((year) => {
      const stats = yearStatsMap.value.get(Number(year)) || null
      const hasAttemptHistory = Number(stats?.attemptCount || 0) > 0
      const status = statusForYear(year)
      const navDisplay = buildYearNavDisplay({ status, hasAttemptHistory, stats })
      const isWeakSpot = Number(weakestYearNumber.value || 0) === Number(year)
      const latestTimeText = hasAttemptHistory && stats?.latestSubmittedAt ? formatDateTime(stats.latestSubmittedAt) : '暂无记录'

      return {
        year,
        stats,
        status,
        hasAttemptHistory,
        attemptText: hasAttemptHistory ? `${stats.attemptCount} 场模拟` : '尚未建立基线',
        mainScore: hasAttemptHistory ? formatScore(stats.latestObjectiveScore, stats.latestObjectiveTotalScore) : '--',
        averageScore: hasAttemptHistory ? `${stats.averageObjectiveScore}` : '--',
        bestScore: hasAttemptHistory ? formatScore(stats.bestObjectiveScore, stats.bestObjectiveTotalScore) : '--',
        latestTimeText,
        navLabel: navDisplay.label,
        navTone: navDisplay.tone,
        navVariant: navDisplay.variant,
        metaText: buildYearMetaText({ status, hasAttemptHistory, latestTimeText }),
        selectedScoreLabel: '最近得分',
        selectedScoreText: hasAttemptHistory ? formatScore(stats.latestObjectiveScore, stats.latestObjectiveTotalScore) : '',
        showSelectedScore: false,
        summaryText: buildYearStateSummary({ year, status, hasAttemptHistory, latestTimeText, stats, isWeakSpot }),
        highlightTag: isWeakSpot && hasAttemptHistory ? { label: '优先补强', tone: 'orange' } : null
      }
    })
    .map((item) => ({
      ...item,
      showSelectedScore: Number(item.year) === Number(unref(selectedYear)) && item.hasAttemptHistory
    }))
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
        reason: '这场考试仍在进行中，先完成这一年，再看下一步安排。',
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
      title: `继续 ${currentSelectedYear} 年主线`,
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
        tags: buildHistoryTags(item),
        resultActionLabel: '查看报告',
        reviewActionLabel: '重新复盘'
      }))
      .slice(0, 6)
  })

  const selectedYearSummary = computed(() => {
    const session = unref(currentSession)
    const year = selectedYearCard.value?.year || Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === Number(year)) {
      return `已作答 ${formatMinutesLong(session.usedMinutes)}，建议先完成本场。`
    }
    if (heroFallbackSnapshot.value?.summaryText) {
      return heroFallbackSnapshot.value.summaryText
    }
    if (!heroActionResolved.value) {
      return ''
    }
    if (selectedYearUpdatingSession.value) {
      return '主观题正在批改，结果生成后可直接查看。'
    }
    if (selectedYearReviewSession.value) {
      return '本场结果已生成，当前待复盘。'
    }
    if (!selectedYearDurationRecommendation.value) {
      return `${year} 年还没有模考记录，先完成首场。`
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
      detail: buildStatusFactDetail(selectedYearCard.value?.status)
    },
    {
      label: '推荐时长',
      value: selectedYearDurationRecommendation.value
        ? `${selectedYearDurationRecommendation.value.recommendedDurationMinutes} 分钟`
        : '--',
      detail: selectedYearDurationRecommendation.value
        ? `标准 ${selectedYearDurationRecommendation.value.standardDurationMinutes} 分钟`
        : '首轮后生成建议'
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
      return `${currentSelectedYear} 年模考仍在进行中。先完成这一场，再看下一步。`
    }
    if (heroFallbackSnapshot.value?.bannerText) {
      return heroFallbackSnapshot.value.bannerText
    }
    if (!heroActionResolved.value) {
      return ''
    }
    if (selectedYearUpdatingSession.value) {
      return '主观题正在批改，稍后回来查看结果。'
    }
    if (selectedYearReviewSession.value) {
      return '本场结果已生成，建议直接进入复盘。'
    }
    if (session?.id) {
      return `还有一场 ${session.year} 年模考未完成，建议先完成。`
    }
    if (selectedYearDurationRecommendation.value) {
      const recommendation = selectedYearDurationRecommendation.value
      return `推荐 ${recommendation.recommendedDurationMinutes} 分钟，标准 ${recommendation.standardDurationMinutes} 分钟。${recommendation.reasonSummary}`
    }
    return `${currentSelectedYear} 年尚无模考记录，现在开始建立基线。`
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
        detail: `${selectedYearStats.value.attemptCount} 场记录`,
        chip: 'AVERAGE',
        tone: trendTone(selectedYearStats.value.trendDelta)
      },
      {
        label: '本年最高分',
        value: formatScore(selectedYearStats.value.bestObjectiveScore, selectedYearStats.value.bestObjectiveTotalScore),
        detail: selectedYearStats.value.latestSubmittedAt
          ? `最近交卷 ${selectedYearCard.value.latestTimeText}`
          : '首场后生成',
        chip: 'TOP',
        tone: 'up'
      },
      {
        label: '本年耗时均值',
        value: formatMinutesCompact(selectedYearStats.value.averageDurationMinutes),
        detail:
          Number(selectedYearStats.value.averageDurationMinutes || 0) > Number(selectedYearDurationRecommendation.value?.standardDurationMinutes || 0)
            ? '最近整体用时偏长'
            : `平均耗时 ${formatMinutesLong(selectedYearStats.value.averageDurationMinutes)}`,
        chip: 'PACE',
        tone: trendTone(selectedYearStats.value.trendDelta)
      },
      {
        label: '本年正确率',
        value: `${selectedYearStats.value.averageObjectiveAccuracy}%`,
        detail: buildAccuracyDetail(selectedYearStats.value),
        chip: 'ACCURACY',
        tone: selectedYearStats.value.latestStatus === 'expired' ? 'down' : 'flat'
      }
    ]
  })

  const dashboardTrendFeedback = computed(() => buildTrendFeedback(selectedYearStats.value, selectedYearDurationRecommendation.value))

  const heroTagList = computed(() => {
    const tags = []
    if (selectedYearCard.value?.status) {
      tags.push({ label: selectedYearCard.value.status.label, tone: selectedYearCard.value.status.tone })
    }
    if (recommendation.value?.year === selectedYearCard.value?.year) {
      tags.push({ label: '建议优先', tone: 'orange' })
    }
    if (!selectedYearCard.value?.hasAttemptHistory) {
      tags.push({ label: '首轮建线', tone: 'emerald' })
    }
    if (selectedYearCard.value?.highlightTag) {
      tags.push(selectedYearCard.value.highlightTag)
    }
    return tags.slice(0, 3)
  })

  const heroMeta = computed(() => ({
    eyebrow: '当前训练卷',
    title: `${selectedYearCard.value?.year || Number(unref(selectedYear) || 0)} 年真题模拟`,
    summary: selectedYearSummary.value,
    secondaryActionLabel: selectedYearHistoryRows.value.length ? '查看记录' : '查看年份'
  }))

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
    heroMeta,
    heroTagList,
    heroActionResolved,
    heroFallbackSnapshot,
    heroBannerText,
    heroBannerActionLabel,
    heroBannerActionMode,
    selectedYearUpdatingSession,
    selectedYearReviewSession,
    selectedYearMetrics,
    dashboardTrendFeedback,
    dashboardStats,
    primaryActionLabel,
    launchChecklist
  }
}
