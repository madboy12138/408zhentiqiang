import { computed, unref } from 'vue'

const emptyOverall = {
  endedSessionCount: 0,
  averageObjectiveScore: 0,
  averageObjectiveAccuracy: 0,
  averageDurationMinutes: 0,
  bestObjectiveScore: 0,
  bestObjectiveTotalScore: 0,
  bestYear: 0,
  latestObjectiveScore: 0,
  latestObjectiveTotalScore: 0,
  latestYear: 0,
  latestSubmittedAt: '',
  latestUsedMinutes: 0,
  recentTrendDelta: 0
}

export function useMockExamLandingPresentation({
  years,
  selectedYear,
  currentSession,
  historyItems,
  statsPayload,
  showAllCrossYearHistory
} = {}) {
  function formatScore(score, total) {
    const s = Number(score || 0)
    const t = Number(total || 0)
    return t ? `${s}/${t}` : `${s}`
  }

  function formatDateTime(value) {
    const timestamp = Date.parse(value || '')
    if (!Number.isFinite(timestamp)) return '暂无记录'
    return new Intl.DateTimeFormat('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).format(timestamp)
  }

  function formatMinutesCompact(value) {
    const minutes = Number(value || 0)
    if (!minutes) return '--'
    return `${Math.floor(minutes / 60)}:${String(Math.round(minutes % 60)).padStart(2, '0')}`
  }

  function formatMinutesLong(value) {
    const minutes = Number(value || 0)
    if (!minutes) return '暂无数据'
    const hour = Math.floor(minutes / 60)
    const minute = Math.round(minutes % 60)
    if (!hour) return `${minute} 分钟`
    return minute ? `${hour} 小时 ${minute} 分` : `${hour} 小时`
  }

  function formatDelta(value) {
    const numeric = Number(value || 0)
    if (!numeric) return '持平'
    return `${numeric > 0 ? '+' : ''}${numeric}`
  }

  function trendTone(value) {
    const numeric = Number(value || 0)
    if (numeric >= 5) return 'up'
    if (numeric <= -5) return 'down'
    return 'flat'
  }

  function trendGlyph(value) {
    const tone = trendTone(value)
    if (tone === 'up') return '↗'
    if (tone === 'down') return '↘'
    return '→'
  }

  function toneColor(tone) {
    if (tone === 'active') return '#2563eb'
    if (tone === 'fresh') return '#4f46e5'
    if (tone === 'warning') return '#d97706'
    if (tone === 'good') return '#059669'
    if (tone === 'alert') return '#dc2626'
    if (tone === 'stable') return '#475569'
    return '#94a3b8'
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

  const analyticsReady = computed(() => Boolean(unref(statsPayload)))
  const historyRows = computed(() => (unref(historyItems) || []).slice(0, 8))

  function progressPercentForYear(year, stats) {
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
    (unref(historyItems) || []).filter((item) => Number(item.year) === Number(unref(selectedYear))).slice(0, 6)
  )

  const recentOtherHistoryRows = computed(() =>
    historyRows.value.filter((item) => Number(item.year) !== Number(unref(selectedYear)))
  )

  const crossYearHistoryRows = computed(() =>
    (recentOtherHistoryRows.value.length ? recentOtherHistoryRows.value : historyRows.value).slice(0, 8)
  )

  const visibleCrossYearHistoryRows = computed(() =>
    unref(showAllCrossYearHistory) ? crossYearHistoryRows.value : crossYearHistoryRows.value.slice(0, 4)
  )

  const hasMoreCrossYearHistory = computed(() => crossYearHistoryRows.value.length > 4)

  const selectedYearSummary = computed(() => {
    const session = unref(currentSession)
    const year = selectedYearCard.value?.year || Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === Number(year)) {
      return `这条主线有一场未完成考试，已作答 ${formatMinutesLong(session.usedMinutes)}，建议先接着做完。`
    }
    if (!selectedYearStats.value) {
      return `${year} 年还没有整卷记录，先完成第一场模拟，后续才能看出这一年的稳定性和波动。`
    }
    if (weakestYear.value?.year === year) {
      return `${year} 年是当前最需要补的年份，建议优先回到这一年做整卷强化。`
    }
    if (fastestYear.value?.year === year && Number(fastestYear.value?.stats?.trendDelta || 0) > 0) {
      return `${year} 年最近提升最明显，可以趁着状态连做一到两场，把进步固化下来。`
    }
    return `${year} 年已经有 ${selectedYearStats.value.attemptCount} 场记录，可以继续围绕这一年追稳定、看趋势。`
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
      return '继续当前考试'
    }
    return `开始 ${currentSelectedYear} 年模拟`
  })

  const heroBannerText = computed(() => {
    const session = unref(currentSession)
    const currentSelectedYear = Number(unref(selectedYear) || 0)

    if (session?.id && Number(session.year) === currentSelectedYear) {
      return `这场 ${currentSelectedYear} 年整卷还没结束，恢复后会直接回到上次离开的题目和剩余时间。`
    }
    if (session?.id) {
      return `当前还有一场 ${session.year} 年整卷未完成，先把它收口会更省力。`
    }
    if (!selectedYearStats.value) {
      return `现在开始 ${currentSelectedYear} 年首轮整卷，就能先把这一年的基线建立起来。`
    }
    return `${currentSelectedYear} 年已经累计 ${selectedYearStats.value.attemptCount} 场记录，现在继续最容易看清这一年的分数走势。`
  })

  const heroBannerActionLabel = computed(() => {
    if (unref(currentSession)?.id) return '继续当前考试'
    if (recommendation.value.action === 'start' && Number(recommendation.value.year) !== Number(unref(selectedYear))) {
      return `进入 ${recommendation.value.year} 年`
    }
    return primaryActionLabel.value
  })

  const overviewFacts = computed(() => [
    {
      label: '全部均分',
      value: overall.value.endedSessionCount ? `${overall.value.averageObjectiveScore}` : '--',
      detail: overall.value.endedSessionCount ? `已完成 ${overall.value.endedSessionCount} 场` : '还没有完整模考记录',
      chip: overall.value.endedSessionCount ? `TREND ${trendGlyph(overall.value.recentTrendDelta)}` : 'AVG',
      tone: trendTone(overall.value.recentTrendDelta)
    },
    {
      label: '最佳年份',
      value: overall.value.bestYear ? `${overall.value.bestYear} 年` : '--',
      detail: overall.value.bestYear ? `最高 ${formatScore(overall.value.bestObjectiveScore, overall.value.bestObjectiveTotalScore)}` : '等待首场成绩',
      chip: 'TOP',
      tone: 'up'
    },
    {
      label: '最近一次',
      value: overall.value.latestYear ? `${overall.value.latestYear} 年` : '--',
      detail: overall.value.latestYear
        ? `${formatScore(overall.value.latestObjectiveScore, overall.value.latestObjectiveTotalScore)} · ${formatDateTime(overall.value.latestSubmittedAt)}`
        : '暂无记录',
      chip: 'RECENT',
      tone: 'flat'
    }
  ])

  const launchChecklist = ['180 分钟整卷', '答题自动保存', '支持中断恢复', '交卷后查看报告']

  const selectedYearMetrics = computed(() => {
    if (!selectedYearStats.value) {
      return [
        { label: '最近成绩', value: '--', detail: '先完成首轮整卷', chip: 'THIS YEAR', tone: 'flat' },
        { label: '平均表现', value: '--', detail: '记录会在这一年里逐步累积', chip: 'ACCURACY', tone: 'flat' },
        { label: '趋势 / 耗时', value: '--', detail: '完成考试后开始追踪', chip: 'PACE', tone: 'flat' }
      ]
    }

    return [
      {
        label: '最近成绩',
        value: formatScore(selectedYearStats.value.latestObjectiveScore, selectedYearStats.value.latestObjectiveTotalScore),
        detail: `${selectedYearStats.value.latestStatus === 'expired' ? '超时交卷' : '正常交卷'} · ${selectedYearCard.value.latestTimeText}`,
        chip: 'THIS YEAR',
        tone: selectedYearStats.value.latestStatus === 'expired' ? 'down' : 'up'
      },
      {
        label: '平均表现',
        value: `${selectedYearStats.value.averageObjectiveScore}`,
        detail: `正确率 ${selectedYearStats.value.averageObjectiveAccuracy}% · ${selectedYearStats.value.attemptCount} 场记录`,
        chip: 'ACCURACY',
        tone: 'flat'
      },
      {
        label: '趋势 / 耗时',
        value: selectedYearCard.value.trendText,
        detail: `平均耗时 ${formatMinutesLong(selectedYearStats.value.averageDurationMinutes)}`,
        chip: 'PACE',
        tone: selectedYearCard.value.trendClass
      }
    ]
  })

  const dashboardStats = computed(() => [...overviewFacts.value, ...selectedYearMetrics.value])

  return {
    formatScore,
    formatDateTime,
    formatMinutesCompact,
    formatMinutesLong,
    formatDelta,
    trendTone,
    trendGlyph,
    toneColor,
    sortedYears,
    overall,
    yearStatsMap,
    analyticsReady,
    historyRows,
    yearCards,
    weakestYear,
    fastestYear,
    recommendation,
    selectedYearCard,
    selectedYearStats,
    selectedYearHistoryRows,
    recentOtherHistoryRows,
    crossYearHistoryRows,
    visibleCrossYearHistoryRows,
    hasMoreCrossYearHistory,
    selectedYearSummary,
    selectedYearFocusFacts,
    heroBannerText,
    heroBannerActionLabel,
    overviewFacts,
    selectedYearMetrics,
    dashboardStats,
    primaryActionLabel,
    launchChecklist
  }
}
