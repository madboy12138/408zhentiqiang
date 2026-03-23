<script setup>
import { computed, ref, watch } from 'vue'
import { createExamSession, fetchCurrentExamSession, fetchExamHistory, fetchExamYearlyStats } from '../services/examApi'
import ExamReviewView from './ExamReviewView.vue'
import ExamResultView from './ExamResultView.vue'
import ExamSessionView from './ExamSessionView.vue'

const props = defineProps({
  years: { type: Array, required: true },
  selectedYear: { type: Number, required: true },
  isLoggedIn: { type: Boolean, default: false }
})

const emit = defineEmits(['update:selectedYear', 'require-login', 'wrong-book-updated'])

const currentSessionLoading = ref(false)
const historyLoading = ref(false)
const statsLoading = ref(false)
const currentSessionErrorText = ref('')
const historyErrorText = ref('')
const statsErrorText = ref('')
const actionErrorText = ref('')
const creating = ref(false)
const currentSession = ref(null)
const historyItems = ref([])
const statsPayload = ref(null)
const activeSessionId = ref(0)
const resultSessionId = ref(0)
const reviewSessionId = ref(0)
const reviewScope = ref('reviewable')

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

const sortedYears = computed(() =>
  [...props.years]
    .map((item) => Number(item))
    .filter((item) => Number.isFinite(item) && item > 0)
    .sort((a, b) => b - a)
)
const overall = computed(() => statsPayload.value?.overall || emptyOverall)
const yearStatsMap = computed(() => {
  const map = new Map()
  for (const item of statsPayload.value?.years || []) map.set(Number(item.year), item)
  return map
})
const analyticsReady = computed(() => Boolean(statsPayload.value))
const historyRows = computed(() => historyItems.value.slice(0, 8))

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

function progressPercentForYear(year, stats) {
  const attempts = Number(stats?.attemptCount || 0)
  const isCurrentYearActive = currentSession.value?.id && Number(currentSession.value.year) === Number(year)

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
  const isCurrentYearActive = currentSession.value?.id && Number(currentSession.value.year) === Number(year)

  if (!stats && !isCurrentYearActive) return '待建立基线'
  if (!stats && isCurrentYearActive) return '首轮进行中'
  if (isCurrentYearActive) return '本轮推进中'
  if (attempts === 1) return '首轮完成'
  if (attempts === 2) return '二轮巩固'
  if (attempts >= 3) return '多轮复盘'
  return '稳步推进'
}

function statusForYear(year, stats) {
  if (currentSession.value?.id && Number(currentSession.value.year) === Number(year)) {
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
  if (currentSession.value?.id) {
    return {
      title: `优先完成 ${currentSession.value.year} 年这场考试`,
      reason: '这场考试仍在进行中，先收口这一年，再看新的节奏安排。',
      action: 'resume',
      year: currentSession.value.year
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
    title: `继续推进 ${props.selectedYear} 年主线`,
    reason: '当前没有未完成考试，也没有明显掉队年份，可以按当前主线继续整卷练习。',
    action: 'start',
    year: props.selectedYear
  }
})

const selectedYearCard = computed(() => {
  const exact = yearCards.value.find((item) => Number(item.year) === Number(props.selectedYear))
  return exact || yearCards.value[0] || null
})
const selectedYearStats = computed(() => selectedYearCard.value?.stats || null)
const selectedYearHistoryRows = computed(() =>
  historyItems.value.filter((item) => Number(item.year) === Number(props.selectedYear)).slice(0, 6)
)
const recentOtherHistoryRows = computed(() =>
  historyRows.value.filter((item) => Number(item.year) !== Number(props.selectedYear))
)
const activeRecordTab = ref('timeline')
const showAllCrossYearHistory = ref(false)
const crossYearHistoryRows = computed(() => (recentOtherHistoryRows.value.length ? recentOtherHistoryRows.value : historyRows.value).slice(0, 8))
const visibleCrossYearHistoryRows = computed(() =>
  showAllCrossYearHistory.value ? crossYearHistoryRows.value : crossYearHistoryRows.value.slice(0, 4)
)
const hasMoreCrossYearHistory = computed(() => crossYearHistoryRows.value.length > 4)

const selectedYearSummary = computed(() => {
  const year = selectedYearCard.value?.year || props.selectedYear
  if (currentSession.value?.id && Number(currentSession.value.year) === Number(year)) {
    return `这条主线有一场未完成考试，已作答 ${formatMinutesLong(currentSession.value.usedMinutes)}，建议先接着做完。`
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

const heroBannerText = computed(() => {
  if (currentSession.value?.id && Number(currentSession.value.year) === Number(props.selectedYear)) {
    return `这场 ${props.selectedYear} 年整卷还没结束，恢复后会直接回到上次离开的题目和剩余时间。`
  }
  if (currentSession.value?.id) {
    return `当前还有一场 ${currentSession.value.year} 年整卷未完成，先把它收口会更省力。`
  }
  if (!selectedYearStats.value) {
    return `现在开始 ${props.selectedYear} 年首轮整卷，就能先把这一年的基线建立起来。`
  }
  return `${props.selectedYear} 年已经累计 ${selectedYearStats.value.attemptCount} 场记录，现在继续最容易看清这一年的分数走势。`
})

const heroBannerActionLabel = computed(() => {
  if (currentSession.value?.id) return '继续当前考试'
  if (recommendation.value.action === 'start' && Number(recommendation.value.year) !== Number(props.selectedYear)) {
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

const primaryActionLabel = computed(() => {
  if (currentSession.value?.id && Number(currentSession.value.year) === Number(props.selectedYear)) {
    return '继续当前考试'
  }
  return `开始 ${props.selectedYear} 年模拟`
})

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

async function loadStats() {
  statsLoading.value = true
  statsErrorText.value = ''
  try {
    statsPayload.value = await fetchExamYearlyStats()
  } catch (error) {
    statsErrorText.value = error?.message || '获取考试统计失败，请稍后重试'
  } finally {
    statsLoading.value = false
  }
}

async function loadLandingData() {
  if (!props.isLoggedIn) {
    currentSession.value = null
    historyItems.value = []
    statsPayload.value = null
    currentSessionErrorText.value = ''
    historyErrorText.value = ''
    statsErrorText.value = ''
    actionErrorText.value = ''
    activeSessionId.value = 0
    resultSessionId.value = 0
    reviewSessionId.value = 0
    return
  }
  await Promise.allSettled([loadCurrentSession(), loadHistory(), loadStats()])
}

async function startExam(year = props.selectedYear) {
  if (!props.isLoggedIn) {
    emit('require-login')
    return
  }
  if (year !== props.selectedYear) emit('update:selectedYear', year)
  creating.value = true
  actionErrorText.value = ''
  try {
    const payload = await createExamSession({ year, durationMinutes: 180 })
    activeSessionId.value = payload.session?.id || 0
    currentSession.value = payload.session
    await loadLandingData()
  } catch (error) {
    if (error?.status === 409 && Number(error?.sessionId || 0) > 0) {
      activeSessionId.value = Number(error.sessionId)
      await loadLandingData()
    } else {
      actionErrorText.value = error?.message || '开始模拟考试失败，请稍后重试'
    }
  } finally {
    creating.value = false
  }
}

function continueCurrentExam() {
  if (currentSession.value?.id) activeSessionId.value = currentSession.value.id
}

function handlePrimaryAction() {
  if (currentSession.value?.id && Number(currentSession.value.year) === Number(props.selectedYear)) {
    continueCurrentExam()
    return
  }
  startExam(props.selectedYear)
}

function handleRecommendation() {
  if (recommendation.value.action === 'resume') {
    continueCurrentExam()
    return
  }
  startExam(recommendation.value.year)
}

function handleHeroBannerAction() {
  if (currentSession.value?.id) {
    continueCurrentExam()
    return
  }
  if (recommendation.value.action === 'start' && Number(recommendation.value.year) !== Number(props.selectedYear)) {
    handleRecommendation()
    return
  }
  handlePrimaryAction()
}

function openHistoryResult(item) {
  if (!item?.id) return
  if (item.status === 'in_progress') {
    activeSessionId.value = item.id
    return
  }
  resultSessionId.value = item.id
}

function openHistoryReview(item) {
  if (item?.id && item.status !== 'in_progress') {
    reviewScope.value = 'reviewable'
    reviewSessionId.value = item.id
  }
}

async function handleSessionSubmitted(payload) {
  activeSessionId.value = 0
  reviewSessionId.value = 0
  reviewScope.value = 'reviewable'
  resultSessionId.value = Number(payload?.sessionId || 0)
  await loadLandingData()
}

async function handleBackToLanding() {
  activeSessionId.value = 0
  await loadLandingData()
}

async function handleResultBack() {
  resultSessionId.value = 0
  reviewSessionId.value = 0
  reviewScope.value = 'reviewable'
  await loadLandingData()
}

function handleStartReview(payload) {
  if (typeof payload === 'object' && payload !== null) {
    reviewScope.value = String(payload.scope || 'reviewable')
    reviewSessionId.value = Number(payload.sessionId || 0)
    return
  }
  reviewScope.value = 'reviewable'
  reviewSessionId.value = Number(payload || 0)
}

watch(() => props.isLoggedIn, () => loadLandingData(), { immediate: true })
watch(() => props.selectedYear, () => {
  activeRecordTab.value = 'timeline'
  showAllCrossYearHistory.value = false
})
</script>

<template>
  <section class="mock-exam-view">
    <ExamSessionView v-if="activeSessionId > 0" :session-id="activeSessionId" @back="handleBackToLanding" @submitted="handleSessionSubmitted" />
    <ExamReviewView
      v-else-if="reviewSessionId > 0"
      :session-id="reviewSessionId"
      :scope="reviewScope"
      @back="reviewSessionId = 0"
      @wrong-book-updated="emit('wrong-book-updated', $event)"
    />
    <ExamResultView v-else-if="resultSessionId > 0" :session-id="resultSessionId" @back="handleResultBack" @start-review="handleStartReview" />

    <template v-else>
      <section v-if="!isLoggedIn" class="login-hero">
        <div class="login-hero-copy">
          <span class="eyebrow">整卷模拟</span>
          <h2>登录后开启你的年份主线</h2>
          <p>登录后会保存整卷进度、历史记录、结果报告和复盘状态，年份推进节奏也会从这里慢慢沉淀下来。</p>
        </div>
        <div class="login-hero-actions">
          <div class="login-feature-list">
            <span v-for="item in launchChecklist" :key="item">{{ item }}</span>
          </div>
          <button type="button" class="btn primary" @click="emit('require-login')">立即登录</button>
        </div>
      </section>

      <template v-else>
        <section class="campaign-shell">
          <aside class="year-sidebar">
            <div class="sidebar-header">
              <span class="eyebrow muted">年份导航</span>
              <h3>按年份推进整卷</h3>
              <p>左侧保持紧凑，只负责切换主线和查看每一年的推进节奏。</p>
            </div>
            <div class="year-nav-shell">
              <div v-if="yearCards.length" class="year-nav-scroll">
                <div class="year-nav">
                  <button
                    v-for="item in yearCards"
                    :key="item.year"
                    type="button"
                    class="year-nav-item"
                    :class="[item.status.tone, { active: item.year === selectedYear }]"
                    @click="emit('update:selectedYear', item.year)"
                  >
                    <div class="year-nav-heading">
                      <strong>{{ item.year }}</strong>
                      <span class="status-tag" :class="item.status.tone">{{ item.status.label }}</span>
                    </div>
                    <div
                      class="year-nav-ring"
                      :style="{ background: `conic-gradient(${item.ringColor} 0 ${item.scoreRingPercent}%, rgba(148, 163, 184, 0.18) ${item.scoreRingPercent}% 100%)` }"
                    >
                      <span>{{ item.scoreRingLabel }}</span>
                    </div>
                  </button>
                </div>
              </div>
              <div v-else class="state sidebar-empty">年份目录还在准备中，稍后会在这里显示可切换年份。</div>
            </div>
          </aside>

          <div class="campaign-main">
            <section class="hero-panel">
              <div class="hero-copy">
                <span class="eyebrow">年份主线</span>
                <h2>{{ selectedYear }} 年整卷主线</h2>
                <p>{{ selectedYearSummary }}</p>
                <div class="hero-tags">
                  <span class="status-tag" :class="selectedYearCard?.status?.tone || 'idle'">{{ selectedYearCard?.status?.label || '未开始' }}</span>
                  <span class="status-tag stable">{{ selectedYearCard?.progressLabel || '待建立基线' }}</span>
                  <span v-if="recommendation.year === selectedYear" class="status-tag active">当前推荐</span>
                  <span v-if="weakestYear?.year === selectedYear" class="status-tag warning">当前最弱</span>
                  <span v-if="fastestYear?.year === selectedYear && fastestYear?.stats?.trendDelta > 0" class="status-tag good">提升最快</span>
                </div>
                <div class="hero-banner">
                  <p>{{ heroBannerText }}</p>
                  <button type="button" class="btn primary" :disabled="creating || !selectedYearCard" @click="handleHeroBannerAction">
                    {{ creating ? '正在创建考试...' : heroBannerActionLabel }}
                  </button>
                </div>
                <p v-if="actionErrorText" class="error-text">{{ actionErrorText }}</p>
                <div class="launch-checklist">
                  <span v-for="item in launchChecklist" :key="item">{{ item }}</span>
                </div>
                <div class="hero-focus-grid">
                  <article v-for="item in selectedYearFocusFacts" :key="item.label" class="hero-focus-card">
                    <span>{{ item.label }}</span>
                    <strong>{{ item.value }}</strong>
                    <p>{{ item.detail }}</p>
                  </article>
                </div>
              </div>
            </section>

            <section class="dashboard-panel">
              <div class="section-copy">
                <span class="eyebrow muted">数据看板</span>
                <h3>把整卷节奏收进一个视图里</h3>
                <p>整体均分、当前年份状态和推进趋势统一放在这里，不再拆成零散小卡片。</p>
              </div>

              <div v-if="statsLoading && !analyticsReady" class="state dashboard-state">正在整理年份主线数据...</div>
              <div v-else-if="statsErrorText && !analyticsReady" class="state error dashboard-state">
                <strong>年份主线暂时不可用</strong>
                <p>{{ statsErrorText }}</p>
              </div>
              <div v-else class="dashboard-grid">
                <article v-for="item in dashboardStats" :key="item.label" class="stat-card" :class="item.tone">
                  <div class="stat-card-top">
                    <span>{{ item.label }}</span>
                    <em>{{ item.chip }}</em>
                  </div>
                  <strong>{{ item.value }}</strong>
                  <p>{{ item.detail }}</p>
                </article>
              </div>
            </section>

            <section class="records-panel task-panel">
              <div class="section-copy">
                <span class="eyebrow muted">记录视图</span>
                <h3>复盘与对照</h3>
                <p>用一个更紧凑的视图切换本年时间线和跨年份对照，减少页面高度占用。</p>
              </div>

              <div class="record-tabs" role="tablist" aria-label="切换记录视图">
                <button
                  type="button"
                  class="record-tab"
                  :class="{ active: activeRecordTab === 'timeline' }"
                  :aria-selected="activeRecordTab === 'timeline'"
                  @click="activeRecordTab = 'timeline'"
                >
                  本年时间线
                </button>
                <button
                  type="button"
                  class="record-tab"
                  :class="{ active: activeRecordTab === 'compare' }"
                  :aria-selected="activeRecordTab === 'compare'"
                  @click="activeRecordTab = 'compare'"
                >
                  跨年份对照
                </button>
              </div>

              <div v-if="activeRecordTab === 'timeline'" class="tab-panel">
                <div class="tab-panel-copy">
                  <h4>{{ selectedYear }} 年时间线</h4>
                  <p>先处理未完成考试，再看同一年的最近记录。操作按钮保持在右侧，方便连续处理。</p>
                </div>

                <div class="task-list">
                  <article v-if="currentSessionLoading" class="task-item placeholder-item">
                    <div class="task-main">
                      <strong>正在检查未完成考试...</strong>
                      <p>稍等一下，系统正在恢复你的最新进度。</p>
                    </div>
                  </article>
                  <article v-else-if="currentSessionErrorText" class="task-item task-alert">
                    <div class="task-main">
                      <strong>继续作答入口暂时不可用</strong>
                      <p>{{ currentSessionErrorText }}</p>
                    </div>
                  </article>
                  <article v-else-if="currentSession?.id" class="task-item featured-task">
                    <div class="task-main">
                      <div class="task-heading">
                        <span class="status-tag active">进行中</span>
                        <strong>{{ currentSession.year }} 年整卷模拟</strong>
                      </div>
                      <p>已作答 {{ formatMinutesLong(currentSession.usedMinutes) }}，继续进入会恢复答题卡和剩余时间。</p>
                    </div>
                    <div class="task-metrics">
                      <div><span>客观题</span><strong>{{ formatScore(currentSession.objectiveScore, currentSession.objectiveTotalScore) }}</strong></div>
                      <div><span>主观题</span><strong>{{ `${currentSession.subjectiveAnsweredCount}/${currentSession.subjectiveTotalCount}` }}</strong></div>
                      <div><span>耗时</span><strong>{{ formatMinutesCompact(currentSession.usedMinutes) }}</strong></div>
                    </div>
                    <div class="task-actions">
                      <button type="button" class="btn primary small" @click="continueCurrentExam">继续考试</button>
                      <button
                        v-if="currentSession.year !== selectedYear"
                        type="button"
                        class="btn ghost small"
                        @click="emit('update:selectedYear', currentSession.year)"
                      >
                        切到 {{ currentSession.year }} 年
                      </button>
                    </div>
                  </article>
                  <article v-else class="task-item empty-task">
                    <div class="task-main">
                      <div class="task-heading">
                        <span class="status-tag idle">空闲</span>
                        <strong>当前没有未完成考试</strong>
                      </div>
                      <p>现在可以直接开启 {{ selectedYear }} 年下一场整卷，继续沿着主线推进。</p>
                    </div>
                    <div class="task-actions">
                      <button type="button" class="btn secondary small" :disabled="creating || !selectedYearCard" @click="handlePrimaryAction">
                        {{ creating ? '正在创建考试...' : primaryActionLabel }}
                      </button>
                    </div>
                  </article>

                  <template v-if="historyLoading">
                    <article class="task-item placeholder-item">
                      <div class="task-main">
                        <strong>正在加载年份记录...</strong>
                        <p>这一年的整卷时间线马上回来。</p>
                      </div>
                    </article>
                  </template>
                  <template v-else-if="historyErrorText">
                    <article class="task-item task-alert">
                      <div class="task-main">
                        <strong>年份记录暂时不可用</strong>
                        <p>{{ historyErrorText }}</p>
                      </div>
                      <div class="task-actions">
                        <button type="button" class="btn secondary small" @click="loadHistory">重新获取</button>
                      </div>
                    </article>
                  </template>
                  <template v-else-if="selectedYearHistoryRows.length">
                    <article v-for="item in selectedYearHistoryRows" :key="item.id" class="task-item timeline-item">
                      <div class="task-main">
                        <div class="task-heading">
                          <span class="status-tag" :class="item.status === 'in_progress' ? 'active' : item.status === 'expired' ? 'alert' : 'fresh'">
                            {{ item.status === 'in_progress' ? '进行中' : item.status === 'expired' ? '超时' : '已完成' }}
                          </span>
                          <strong>{{ item.year }} 年整卷模拟</strong>
                        </div>
                        <p>{{ formatDateTime(item.submittedAt || item.startedAt) }} · 适合回看这一年的分数、耗时和主观题完成情况。</p>
                      </div>
                      <div class="task-metrics timeline-metrics">
                        <div><span>客观题</span><strong>{{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</strong></div>
                        <div><span>主观题</span><strong>{{ `${item.subjectiveAnsweredCount}/${item.subjectiveTotalCount}` }}</strong></div>
                        <div><span>耗时</span><strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong></div>
                      </div>
                      <div class="task-actions">
                        <button v-if="item.status === 'in_progress'" type="button" class="btn primary small" @click="openHistoryResult(item)">继续作答</button>
                        <template v-else>
                          <button type="button" class="btn secondary small" @click="openHistoryResult(item)">查看报告</button>
                          <button type="button" class="btn ghost small" @click="openHistoryReview(item)">进入复盘</button>
                        </template>
                      </div>
                    </article>
                  </template>
                  <article v-else class="task-item empty-task">
                    <div class="task-main">
                      <div class="task-heading">
                        <span class="status-tag idle">未开始</span>
                        <strong>{{ selectedYear }} 年还没有时间线记录</strong>
                      </div>
                      <p>先完成这一年的第一场整卷，后面这里会自然变成你的年份复盘轨迹。</p>
                    </div>
                  </article>
                </div>
              </div>

              <div v-else class="tab-panel">
                <div class="tab-panel-copy">
                  <h4>跨年份对照</h4>
                  <p>把其它年份的最近状态收成紧凑列表，方便判断切换主线以后是否真的有效。</p>
                </div>

                <div class="task-list compact-list">
                  <article v-if="historyLoading" class="task-item placeholder-item">
                    <div class="task-main">
                      <strong>正在加载全部记录...</strong>
                      <p>最近几场整卷会在这里汇总。</p>
                    </div>
                  </article>
                  <article v-else-if="historyErrorText" class="task-item task-alert">
                    <div class="task-main">
                      <strong>历史记录暂时不可用</strong>
                      <p>{{ historyErrorText }}</p>
                    </div>
                    <div class="task-actions">
                      <button type="button" class="btn secondary small" @click="loadHistory">重新获取</button>
                    </div>
                  </article>
                  <template v-else-if="crossYearHistoryRows.length">
                    <article
                      v-for="item in visibleCrossYearHistoryRows"
                      :key="item.id"
                      class="task-item compact-task-item"
                    >
                      <div class="task-main">
                        <div class="task-heading">
                          <span class="status-tag" :class="item.status === 'in_progress' ? 'active' : item.status === 'expired' ? 'alert' : 'stable'">
                            {{ item.year }} 年
                          </span>
                          <strong>{{ item.status === 'in_progress' ? '整卷进行中' : '最近一场记录' }}</strong>
                        </div>
                        <p>{{ formatDateTime(item.submittedAt || item.startedAt) }} · 客观题 {{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</p>
                      </div>
                      <div class="task-metrics compact-metrics-row">
                        <div><span>耗时</span><strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong></div>
                      </div>
                      <div class="task-actions">
                        <button v-if="item.status === 'in_progress'" type="button" class="btn primary small" @click="openHistoryResult(item)">继续作答</button>
                        <template v-else>
                          <button type="button" class="btn secondary small" @click="openHistoryResult(item)">查看报告</button>
                          <button type="button" class="btn ghost small" @click="openHistoryReview(item)">进入复盘</button>
                        </template>
                      </div>
                    </article>
                  </template>
                  <article v-else class="task-item empty-task">
                    <div class="task-main">
                      <div class="task-heading">
                        <span class="status-tag idle">空白</span>
                        <strong>还没有跨年份记录</strong>
                      </div>
                      <p>完成第一场整卷后，这里会开始帮你对比不同年份的推进效果。</p>
                    </div>
                  </article>
                </div>
                <div v-if="hasMoreCrossYearHistory" class="more-link-row">
                  <button type="button" class="text-link-btn" @click="showAllCrossYearHistory = !showAllCrossYearHistory">
                    {{ showAllCrossYearHistory ? '收起记录' : '查看更多' }}
                  </button>
                </div>
              </div>
            </section>
          </div>
        </section>
      </template>
    </template>
  </section>
</template>

<style scoped>
.mock-exam-view {
  --text-strong: #0f172a;
  --text-body: #475569;
  --text-muted: #64748b;
  --panel-bg: rgba(255, 255, 255, 0.92);
  --panel-border: rgba(148, 163, 184, 0.18);
  --primary: #2563eb;
  --primary-dark: #1d4ed8;
  --shadow-sm: 0 14px 34px rgba(15, 23, 42, 0.06);
  --shadow-md: 0 24px 48px rgba(15, 23, 42, 0.08);
  display: grid;
  gap: 1.4rem;
  padding: 0.35rem 0 0.85rem;
  color: var(--text-body);
}

.campaign-shell {
  display: grid;
  grid-template-columns: minmax(260px, 288px) minmax(0, 1fr);
  gap: 1.25rem;
  align-items: start;
}

.campaign-main {
  display: grid;
  gap: 1.25rem;
}

.year-sidebar,
.hero-panel,
.dashboard-panel,
.task-panel,
.login-hero {
  border: 1px solid var(--panel-border);
  border-radius: 28px;
  background: var(--panel-bg);
  box-shadow: var(--shadow-sm);
  backdrop-filter: blur(18px);
}

.year-sidebar,
.dashboard-panel,
.task-panel,
.login-hero {
  padding: 1.2rem;
}

.year-sidebar {
  position: sticky;
  top: 1.5rem;
  align-self: start;
  max-height: calc(100vh - 3rem);
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 1rem;
  overflow: hidden;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.12), transparent 34%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(247, 250, 255, 0.94) 100%);
}

.sidebar-header,
.section-copy,
.login-hero-copy {
  display: grid;
  gap: 0.42rem;
}

.section-copy h3,
.sidebar-header h3,
.login-hero-copy h2 {
  margin: 0;
  color: var(--text-strong);
}

.section-copy h3,
.sidebar-header h3 {
  font-size: 1.28rem;
}

.section-copy p,
.sidebar-header p,
.hero-copy p,
.hero-focus-card p,
.task-main p,
.login-hero-copy p,
.state p {
  margin: 0;
  color: var(--text-body);
  line-height: 1.68;
}

.login-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) auto;
  gap: 1rem;
  align-items: center;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.16), transparent 30%),
    radial-gradient(circle at right center, rgba(79, 70, 229, 0.1), transparent 28%),
    linear-gradient(135deg, #ffffff 0%, #f8fbff 54%, #edf4ff 100%);
}

.login-hero-copy h2 {
  font-size: clamp(2rem, 4vw, 3rem);
  line-height: 1;
}

.login-hero-actions {
  display: grid;
  gap: 0.85rem;
  justify-items: start;
}

.hero-panel {
  display: grid;
  gap: 1.35rem;
  padding: 1.55rem;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.18), transparent 30%),
    radial-gradient(circle at 88% 18%, rgba(79, 70, 229, 0.14), transparent 28%),
    linear-gradient(135deg, #ffffff 0%, #f8fbff 55%, #edf4ff 100%);
  box-shadow: 0 28px 56px rgba(37, 99, 235, 0.1);
}

.hero-copy {
  display: grid;
  gap: 1rem;
  align-content: start;
}

.hero-copy h2 {
  margin: 0;
  color: var(--text-strong);
  font-size: clamp(2.25rem, 4vw, 3.7rem);
  line-height: 0.95;
  letter-spacing: -0.045em;
  max-width: 9ch;
}

.hero-tags,
.launch-checklist,
.login-feature-list,
.actions,
.task-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}

.launch-checklist span,
.login-feature-list span {
  display: inline-flex;
  align-items: center;
  padding: 0.52rem 0.82rem;
  border-radius: 999px;
  border: 1px solid rgba(191, 219, 254, 0.68);
  background: rgba(255, 255, 255, 0.78);
  color: #1e3a8a;
  font-size: 0.79rem;
  font-weight: 700;
}

.hero-focus-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.8rem;
}

.hero-focus-card {
  padding: 0.95rem 1rem;
  display: grid;
  gap: 0.28rem;
  border-radius: 22px;
  border: 1px solid rgba(255, 255, 255, 0.78);
  background: rgba(255, 255, 255, 0.76);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.72);
}

.hero-focus-card span,
.stat-card-top span,
.task-metrics span {
  color: var(--text-muted);
  font-size: 0.74rem;
  font-weight: 700;
}

.hero-focus-card strong,
.task-main strong,
.task-metrics strong,
.year-nav-heading strong {
  color: var(--text-strong);
}

.hero-focus-card strong {
  font-size: 1.28rem;
  line-height: 1;
}

.hero-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.95rem 1rem;
  border-radius: 20px;
  border: 1px solid rgba(147, 197, 253, 0.52);
  background: rgba(239, 246, 255, 0.96);
}

.hero-banner p {
  margin: 0;
  flex: 1 1 auto;
  color: #1e40af;
  line-height: 1.65;
  font-weight: 600;
}

.hero-banner .btn {
  flex-shrink: 0;
}

.dashboard-panel {
  display: grid;
  gap: 1rem;
  background:
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.2), transparent 28%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(247, 250, 255, 0.96) 100%);
}

.dashboard-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.85rem;
}

.stat-card {
  padding: 1rem 1.02rem;
  display: grid;
  gap: 0.28rem;
  border-radius: 22px;
  border: 1px solid rgba(191, 219, 254, 0.4);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 252, 0.96) 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
}

.stat-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.stat-card-top em {
  display: inline-flex;
  align-items: center;
  padding: 0.3rem 0.54rem;
  border-radius: 999px;
  font-style: normal;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.02em;
  background: rgba(239, 246, 255, 0.92);
  color: var(--primary-dark);
}

.stat-card strong {
  color: var(--text-strong);
  font-size: clamp(1.8rem, 2.4vw, 2.3rem);
  line-height: 0.98;
  letter-spacing: -0.03em;
}

.stat-card.up em {
  background: rgba(220, 252, 231, 0.9);
  color: #047857;
}

.stat-card.down em {
  background: rgba(254, 226, 226, 0.92);
  color: #b91c1c;
}

.stat-card.flat em {
  background: rgba(241, 245, 249, 0.92);
  color: #475569;
}

.task-panel {
  display: grid;
  gap: 1rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(249, 251, 255, 0.96) 100%);
}

.records-panel {
  gap: 1.1rem;
}

.record-tabs {
  width: fit-content;
  display: inline-grid;
  grid-auto-flow: column;
  gap: 0.35rem;
  padding: 0.28rem;
  border-radius: 16px;
  background: rgba(241, 245, 249, 0.96);
  border: 1px solid rgba(148, 163, 184, 0.16);
}

.record-tab {
  min-width: 124px;
  padding: 0.62rem 0.9rem;
  border: 0;
  border-radius: 12px;
  background: transparent;
  color: var(--text-muted);
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
  transition: background 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}

.record-tab.active {
  background: #ffffff;
  color: var(--text-strong);
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.08);
}

.tab-panel {
  display: grid;
  gap: 0.9rem;
}

.tab-panel-copy {
  display: grid;
  gap: 0.28rem;
}

.tab-panel-copy h4 {
  margin: 0;
  color: var(--text-strong);
  font-size: 1.06rem;
}

.tab-panel-copy p {
  margin: 0;
  color: var(--text-body);
  line-height: 1.62;
}

.year-nav {
  display: grid;
  gap: 0.82rem;
}

.year-nav-shell {
  position: relative;
  min-height: 0;
}

.year-nav-shell::before,
.year-nav-shell::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  height: 18px;
  pointer-events: none;
  z-index: 1;
}

.year-nav-shell::before {
  top: 0;
  border-top: 1px solid rgba(148, 163, 184, 0.1);
  background: linear-gradient(180deg, rgba(247, 250, 255, 0.98) 0%, rgba(247, 250, 255, 0) 100%);
}

.year-nav-shell::after {
  bottom: 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.1);
  background: linear-gradient(0deg, rgba(247, 250, 255, 0.98) 0%, rgba(247, 250, 255, 0) 100%);
}

.year-nav-scroll {
  max-height: calc(100vh - 210px);
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 0.25rem 0.35rem 0.35rem 0;
  margin-right: -0.35rem;
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.35) transparent;
}

.year-nav-scroll::-webkit-scrollbar {
  width: 6px;
}

.year-nav-scroll::-webkit-scrollbar-track {
  background: transparent;
}

.year-nav-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.3);
}

.year-nav-scroll:hover::-webkit-scrollbar-thumb {
  background: rgba(100, 116, 139, 0.42);
}

.task-list {
  display: grid;
  gap: 0;
}

.year-nav-item {
  padding: 0.9rem 0.95rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  text-align: left;
  border: 1px solid rgba(148, 163, 184, 0.14);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.84);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}

.year-nav-item:hover,
.btn:hover:not(:disabled) {
  transform: translateY(-2px);
}

.year-nav-item:hover {
  border-color: rgba(96, 165, 250, 0.28);
  box-shadow: 0 18px 32px rgba(15, 23, 42, 0.07);
}

.year-nav-item.active {
  border-color: rgba(37, 99, 235, 0.34);
  background:
    radial-gradient(circle at top left, rgba(191, 219, 254, 0.72), transparent 48%),
    linear-gradient(180deg, rgba(229, 238, 255, 0.96) 0%, rgba(241, 246, 255, 0.98) 100%);
  box-shadow: 0 20px 38px rgba(37, 99, 235, 0.14);
}

.year-nav-item.idle {
  background: rgba(248, 250, 252, 0.88);
}

.year-nav-heading,
.task-heading {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.year-nav-heading {
  flex-wrap: wrap;
}

.year-nav-heading strong {
  font-size: 1.18rem;
  line-height: 1;
}

.year-nav-ring {
  width: 62px;
  height: 62px;
  padding: 4px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  border-radius: 999px;
}

.year-nav-ring span {
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  border-radius: 999px;
  background: #ffffff;
  color: var(--text-strong);
  font-size: 0.68rem;
  font-weight: 800;
}

.task-item {
  padding: 1rem 0;
  display: grid;
  grid-template-columns: minmax(0, 1.18fr) auto auto;
  gap: 0.92rem;
  align-items: center;
  border: 0;
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  transition: background 0.2s ease, border-color 0.2s ease;
}

.task-list > .task-item:last-child {
  border-bottom: 0;
}

.task-item:hover {
  border-color: rgba(96, 165, 250, 0.3);
  background: rgba(248, 250, 252, 0.72);
}

.timeline-item {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 1.1rem;
}

.featured-task {
  border-bottom-color: rgba(96, 165, 250, 0.32);
  background: linear-gradient(90deg, rgba(239, 246, 255, 0.74) 0%, rgba(255, 255, 255, 0) 70%);
}

.empty-task {
  color: var(--text-body);
}

.task-alert {
  border-bottom-color: rgba(248, 113, 113, 0.3);
  background: linear-gradient(90deg, rgba(254, 242, 242, 0.78) 0%, rgba(255, 255, 255, 0) 72%);
}

.placeholder-item {
  background: linear-gradient(90deg, rgba(241, 245, 249, 0.72) 0%, rgba(255, 255, 255, 0) 72%);
}

.task-main {
  display: grid;
  gap: 0.35rem;
  min-width: 0;
}

.task-main strong {
  font-size: 1.03rem;
}

.timeline-item .task-main {
  flex: 1 1 380px;
  min-width: 320px;
}

.task-heading {
  flex-wrap: wrap;
}

.task-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(84px, auto));
  gap: 1rem;
}

.task-metrics div {
  padding: 0;
  display: grid;
  gap: 0.22rem;
  border: 0;
  background: transparent;
}

.task-metrics strong {
  font-size: 0.92rem;
}

.timeline-metrics {
  flex: 0 0 auto;
  min-width: 290px;
  align-items: center;
  justify-items: start;
}

.compact-metrics-row {
  grid-template-columns: minmax(96px, auto);
}

.task-actions {
  justify-content: flex-end;
  align-items: center;
}

.timeline-item .task-actions {
  flex: 0 0 auto;
  min-width: 148px;
  margin-left: auto;
}

.eyebrow,
.status-tag {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 800;
}

.eyebrow {
  width: fit-content;
  padding: 0.3rem 0.58rem;
  background: rgba(219, 234, 254, 0.9);
  color: var(--primary-dark);
}

.eyebrow.muted {
  background: rgba(241, 245, 249, 0.92);
  color: #475569;
}

.status-tag {
  padding: 0.3rem 0.62rem;
  border: 1px solid transparent;
}

.status-tag.active {
  background: rgba(219, 234, 254, 0.92);
  color: #1d4ed8;
}

.status-tag.fresh {
  background: rgba(238, 242, 255, 0.96);
  color: #4338ca;
}

.status-tag.warning {
  background: rgba(255, 237, 213, 0.96);
  color: #c2410c;
}

.status-tag.good {
  background: rgba(220, 252, 231, 0.94);
  color: #047857;
}

.status-tag.alert {
  background: rgba(254, 226, 226, 0.94);
  color: #b91c1c;
}

.status-tag.stable {
  background: rgba(241, 245, 249, 0.96);
  color: #334155;
}

.status-tag.idle {
  background: rgba(241, 245, 249, 0.96);
  color: #64748b;
}

.state {
  padding: 1rem 1.05rem;
  border-radius: 20px;
  border: 1px dashed rgba(148, 163, 184, 0.28);
  background: rgba(248, 250, 252, 0.86);
  color: var(--text-body);
}

.state strong {
  display: block;
  margin-bottom: 0.35rem;
  color: var(--text-strong);
}

.sidebar-empty,
.dashboard-state {
  min-height: 108px;
  display: grid;
  place-items: center;
  text-align: center;
}

.state.error,
.error-text {
  color: #b91c1c;
}

.error-text {
  margin: 0;
  font-size: 0.84rem;
  font-weight: 700;
}

.more-link-row {
  display: flex;
  justify-content: center;
  padding-top: 0.8rem;
}

.text-link-btn {
  border: 0;
  background: transparent;
  color: var(--primary-dark);
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
  padding: 0.2rem 0.35rem;
}

.text-link-btn:hover {
  text-decoration: underline;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 18px;
  border: 1px solid transparent;
  padding: 0.72rem 1rem;
  font-size: 0.84rem;
  font-weight: 800;
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease, background 0.2s ease;
}

.btn.primary {
  background: linear-gradient(180deg, var(--primary) 0%, var(--primary-dark) 100%);
  color: #ffffff;
  box-shadow: 0 14px 28px rgba(37, 99, 235, 0.22);
}

.btn.secondary {
  border-color: rgba(148, 163, 184, 0.22);
  background: rgba(255, 255, 255, 0.96);
  color: var(--text-strong);
}

.btn.ghost {
  border-color: rgba(191, 219, 254, 0.62);
  background: rgba(239, 246, 255, 0.76);
  color: var(--primary-dark);
}

.btn.small {
  padding: 0.5rem 0.78rem;
  font-size: 0.76rem;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  box-shadow: none;
}

@media (max-width: 1240px) {
  .campaign-shell {
    grid-template-columns: 1fr;
  }

  .year-sidebar {
    position: static;
    max-height: none;
  }

  .year-nav-shell::before,
  .year-nav-shell::after {
    display: none;
  }

  .year-nav-scroll {
    max-height: none;
    overflow: visible;
    padding-right: 0;
    margin-right: 0;
    scrollbar-width: auto;
  }
}

@media (max-width: 940px) {
  .dashboard-grid,
  .hero-focus-grid {
    grid-template-columns: 1fr;
  }

  .hero-banner,
  .task-item,
  .compact-task-item {
    grid-template-columns: 1fr;
  }

  .record-tabs {
    width: 100%;
    grid-auto-flow: row;
  }

  .record-tab {
    width: 100%;
  }

  .hero-banner {
    flex-direction: column;
    align-items: flex-start;
  }

  .task-actions {
    justify-content: flex-start;
  }

  .timeline-item {
    flex-wrap: wrap;
  }

  .timeline-item .task-actions {
    margin-left: 0;
  }
}

@media (max-width: 720px) {
  .mock-exam-view {
    gap: 1rem;
  }

  .year-sidebar,
  .dashboard-panel,
  .task-panel,
  .login-hero,
  .hero-panel {
    padding: 1rem;
    border-radius: 24px;
  }

  .login-hero {
    grid-template-columns: 1fr;
  }

  .dashboard-grid {
    grid-template-columns: 1fr;
  }

  .task-metrics {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .hero-copy h2,
  .login-hero-copy h2 {
    font-size: clamp(1.9rem, 8vw, 2.5rem);
  }

  .launch-checklist span,
  .login-feature-list span,
  .actions > *,
  .task-actions > * {
    width: 100%;
    justify-content: center;
  }
}
</style>
