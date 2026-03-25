import { computed, unref } from 'vue'
import {
  emptyOverall,
  formatDateTime,
  formatMinutesCompact,
  formatDelta,
  formatMinutesLong,
  formatScore,
  toneColor,
  trendTone
} from '../utils/mockExamLandingFormatters'

// 统一封装模考首页的展示推导规则。视图层保持声明式，
// 标签文案、推荐逻辑和兜底状态都在这里由原始数据派生出来。

export function useMockExamLandingSelectors({
  years,
  selectedYear,
  currentSession,
  historyItems,
  statsPayload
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

  const analyticsReady = computed(() => Boolean(unref(statsPayload)))
  function progressPercentForYear(year, stats) {
    // 即使某一年还没有历史记录，也保留一个最小进度环，
    // 避免左侧年份导航在首场考试前显得完全塌掉。
    const attempts = Number(stats?.attemptCount || 0)
    const session = unref(currentSession)
    const isCurrentYearActive = session?.id && Number(session.year) === Number(year)

    if (!stats && !isCurrentYearActive) return 4
    if (!stats && isCurrentYearActive) return 24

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

  function progressLabelForYear(year, stats) {
    const attempts = Number(stats?.attemptCount || 0)
    const session = unref(currentSession)
    const isCurrentYearActive = session?.id && Number(session.year) === Number(year)

    if (!stats && !isCurrentYearActive) return '待建立基线'
    if (!stats && isCurrentYearActive) return '首轮进行中'
    if (isCurrentYearActive) return '本轮推进中'
    if (attempts === 1) return '首轮完成'
    if (attempts === 2) return '二轮巩固'
    if (attempts >= 3) return '多轮复盘'
    return '稳步推进'
  }

  function statusForYear(year, stats) {
    const session = unref(currentSession)

    if (session?.id && Number(session.year) === Number(year)) {
      return { label: '进行中', tone: 'active' }
    }
    if (!stats) return { label: '未开始', tone: 'idle' }
    if (stats.attemptCount === 1) return { label: '首轮完成', tone: 'fresh' }
    if (stats.averageObjectiveScore <= overall.value.averageObjectiveScore - 5) return { label: '待提升', tone: 'warning' }
    if (stats.trendDelta >= 5) return { label: '进步明显', tone: 'good' }
    if (stats.trendDelta <= -5) return { label: '最近回落', tone: 'alert' }
    return { label: '稳定推进', tone: 'stable' }
  }

  const yearCards = computed(() =>
    sortedYears.value.map((year) => {
      const stats = yearStatsMap.value.get(Number(year)) || null
      const status = statusForYear(year, stats)
      return {
        year,
        stats,
        status,
        attemptText: stats ? `${stats.attemptCount} 场模拟` : '尚未建立基线',
        mainScore: stats ? formatScore(stats.latestObjectiveScore, stats.latestObjectiveTotalScore) : '--',
        averageScore: stats ? `${stats.averageObjectiveScore}` : '--',
        bestScore: stats ? formatScore(stats.bestObjectiveScore, stats.bestObjectiveTotalScore) : '--',
        trendText: stats ? formatDelta(stats.trendDelta) : '未记录',
        trendClass: stats ? trendTone(stats.trendDelta) : 'flat',
        latestTimeText: stats?.latestSubmittedAt ? formatDateTime(stats.latestSubmittedAt) : '暂无记录',
        scoreRingPercent: scoreRingPercentForYear(year, stats),
        scoreRingLabel: stats ? `${stats.latestObjectiveScore}` : '--',
        progressLabel: progressLabelForYear(year, stats),
        ringColor: toneColor(status.tone)
      }
    })
  )

  const weakestYear = computed(() => {
    const items = yearCards.value.filter((item) => item.stats)
    return items.length
      ? [...items].sort((a, b) => (a.stats?.averageObjectiveScore || 0) - (b.stats?.averageObjectiveScore || 0))[0]
      : null
  })

  const fastestYear = computed(() => {
    const items = yearCards.value.filter((item) => item.stats)
    return items.length
      ? [...items].sort((a, b) => (b.stats?.trendDelta || 0) - (a.stats?.trendDelta || 0))[0]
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
    const unstarted = yearCards.value.find((item) => !item.stats)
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

  const selectedYearHistoryRows = computed(() =>
    [...(unref(historyItems) || [])]
      .filter((item) => Number(item.year) === Number(unref(selectedYear)))
      .sort((left, right) => {
        const leftTime = Date.parse(left?.submittedAt || left?.startedAt || '') || 0
        const rightTime = Date.parse(right?.submittedAt || right?.startedAt || '') || 0
        return rightTime - leftTime
      })
      .slice(0, 6)
  )

  const selectedYearSummary = computed(() => {
    const session = unref(currentSession)
    const year = selectedYearCard.value?.year || Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === Number(year)) {
      return `本卷已作答 ${formatMinutesLong(session.usedMinutes)}，建议先完成当前模考。`
    }
    if (!selectedYearStats.value) {
      return `${year} 年还没有模考记录，建议先完成首场，建立能力基线。`
    }
    if (weakestYear.value?.year === year) {
      return `${year} 年仍是当前短板，建议优先补强，尽快拉齐整体节奏。`
    }
    if (fastestYear.value?.year === year && Number(fastestYear.value?.stats?.trendDelta || 0) > 0) {
      return '近期在这部分的得分率稳步上升，建议趁热打铁，继续巩固手感。'
    }
    return `${year} 年已完成 ${selectedYearStats.value.attemptCount} 场模考，继续练习，保持稳定输出。`
  })

  const selectedYearFocusFacts = computed(() => [
    {
      label: '当前状态',
      value: selectedYearCard.value?.status?.label || '未开始',
      detail: selectedYearCard.value?.progressLabel || '待建立基线'
    },
    {
      label: '最近成绩',
      value: selectedYearCard.value?.mainScore || '--',
      detail: selectedYearCard.value?.latestTimeText || '暂无记录'
    },
    {
      label: '年份均分',
      value: selectedYearCard.value?.averageScore || '--',
      detail: selectedYearStats.value
        ? `正确率 ${selectedYearStats.value.averageObjectiveAccuracy}%`
        : '完成首轮后开始沉淀'
    }
  ])

  const primaryActionLabel = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === currentSelectedYear) {
      return '继续模考'
    }
    return `开始 ${currentSelectedYear} 年模考`
  })

  const heroBannerText = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === currentSelectedYear) {
      return `${currentSelectedYear} 年模考仍在进行中。继续作答，保持答题节奏。`
    }
    if (session?.id) {
      return `还有一场 ${session.year} 年模考未完成，建议先收口，再开启新卷。`
    }
    if (!selectedYearStats.value) {
      return `${currentSelectedYear} 年尚无模考记录。现在开始，先建立这一年的能力基线。`
    }
    return `${currentSelectedYear} 年已完成 ${selectedYearStats.value.attemptCount} 场模考。继续练习，生成更精准的能力模型。`
  })

  const heroBannerActionLabel = computed(() => {
    return unref(currentSession)?.id ? '继续模考' : primaryActionLabel.value
  })

  const launchChecklist = ['180 分钟整卷', '答题自动保存', '支持中断恢复', '交卷后查看报告']

  const selectedYearMetrics = computed(() => {
    if (!selectedYearStats.value) {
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
        tone: selectedYearCard.value.trendClass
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
    weakestYear,
    fastestYear,
    recommendation,
    selectedYearCard,
    selectedYearStats,
    selectedYearHistoryRows,
    selectedYearSummary,
    selectedYearFocusFacts,
    heroBannerText,
    heroBannerActionLabel,
    selectedYearMetrics,
    dashboardStats,
    primaryActionLabel,
    launchChecklist
  }
}
