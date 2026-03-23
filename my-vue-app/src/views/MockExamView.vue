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

const emit = defineEmits(['update:selectedYear', 'require-login'])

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
      latestTimeText: stats?.latestSubmittedAt ? formatDateTime(stats.latestSubmittedAt) : '暂无记录'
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
      actionLabel: '继续当前模考',
      year: currentSession.value.year
    }
  }
  if (weakestYear.value?.stats) {
    const gap = Math.max(overall.value.averageObjectiveScore - weakestYear.value.stats.averageObjectiveScore, 0).toFixed(1)
    return {
      title: `${weakestYear.value.year} 年是当前优先补强点`,
      reason: `${weakestYear.value.year} 年均分比整体均分低 ${gap} 分，适合先集中补这一年。`,
      action: 'start',
      actionLabel: `按推荐开始 ${weakestYear.value.year} 年模拟`,
      year: weakestYear.value.year
    }
  }
  const unstarted = yearCards.value.find((item) => !item.stats)
  if (unstarted) {
    return {
      title: `先建立 ${unstarted.year} 年基线`,
      reason: '这一年还没有完整记录，先做首轮，后面年份节奏才更清楚。',
      action: 'start',
      actionLabel: `按推荐开始 ${unstarted.year} 年模拟`,
      year: unstarted.year
    }
  }
  return {
    title: `继续推进 ${props.selectedYear} 年主线`,
    reason: '当前没有未完成考试，也没有明显掉队年份，可以按当前主线继续整卷练习。',
    action: 'start',
    actionLabel: `按推荐开始 ${props.selectedYear} 年模拟`,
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
  historyRows.value.filter((item) => Number(item.year) !== Number(props.selectedYear)).slice(0, 6)
)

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

const overviewFacts = computed(() => [
  {
    label: '全部均分',
    value: overall.value.endedSessionCount ? `${overall.value.averageObjectiveScore}` : '--',
    detail: overall.value.endedSessionCount ? `已完成 ${overall.value.endedSessionCount} 场` : '还没有完整模考记录'
  },
  {
    label: '最佳年份',
    value: overall.value.bestYear ? `${overall.value.bestYear} 年` : '--',
    detail: overall.value.bestYear ? `最高 ${formatScore(overall.value.bestObjectiveScore, overall.value.bestObjectiveTotalScore)}` : '等待首场成绩'
  },
  {
    label: '最近一次',
    value: overall.value.latestYear ? `${overall.value.latestYear} 年` : '--',
    detail: overall.value.latestYear
      ? `${formatScore(overall.value.latestObjectiveScore, overall.value.latestObjectiveTotalScore)} · ${formatDateTime(overall.value.latestSubmittedAt)}`
      : '暂无记录'
  }
])

const selectedYearMetrics = computed(() => {
  if (!selectedYearStats.value) {
    return [
      { label: '最近成绩', value: '--', detail: '先完成首轮模拟' },
      { label: '平均成绩', value: '--', detail: '建立这一年基线' },
      { label: '最佳成绩', value: '--', detail: '后续会自动累积' },
      { label: '趋势 / 耗时', value: '--', detail: '完成考试后开始追踪' }
    ]
  }
  return [
    {
      label: '最近成绩',
      value: formatScore(selectedYearStats.value.latestObjectiveScore, selectedYearStats.value.latestObjectiveTotalScore),
      detail: `${selectedYearStats.value.latestStatus === 'expired' ? '超时交卷' : '正常交卷'} · ${selectedYearCard.value.latestTimeText}`
    },
    {
      label: '平均成绩',
      value: `${selectedYearStats.value.averageObjectiveScore}`,
      detail: `正确率 ${selectedYearStats.value.averageObjectiveAccuracy}%`
    },
    {
      label: '最佳成绩',
      value: formatScore(selectedYearStats.value.bestObjectiveScore, selectedYearStats.value.bestObjectiveTotalScore),
      detail: `${selectedYearStats.value.attemptCount} 场累计记录`
    },
    {
      label: '趋势 / 耗时',
      value: selectedYearCard.value.trendText,
      detail: `平均耗时 ${formatMinutesLong(selectedYearStats.value.averageDurationMinutes)}`
    }
  ]
})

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

function openHistoryResult(item) {
  if (!item?.id) return
  if (item.status === 'in_progress') {
    activeSessionId.value = item.id
    return
  }
  resultSessionId.value = item.id
}

function openHistoryReview(item) {
  if (item?.id && item.status !== 'in_progress') reviewSessionId.value = item.id
}

async function handleSessionSubmitted(payload) {
  activeSessionId.value = 0
  reviewSessionId.value = 0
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
  await loadLandingData()
}

function handleStartReview(sessionId) {
  reviewSessionId.value = Number(sessionId || 0)
}

watch(() => props.isLoggedIn, () => loadLandingData(), { immediate: true })
</script>

<template>
  <section class="mock-exam-view">
    <ExamSessionView v-if="activeSessionId > 0" :session-id="activeSessionId" @back="handleBackToLanding" @submitted="handleSessionSubmitted" />
    <ExamReviewView v-else-if="reviewSessionId > 0" :session-id="reviewSessionId" @back="reviewSessionId = 0" />
    <ExamResultView v-else-if="resultSessionId > 0" :session-id="resultSessionId" @back="handleResultBack" @start-review="handleStartReview" />

    <template v-else>
      <header class="hero panel">
        <div class="hero-copy">
          <span class="eyebrow">整卷作战地图</span>
          <h2>把年份当作主线推进，先决定现在该打哪一年，再进入下一场</h2>
          <p>左侧是年份主线，右侧展开当前年份的整卷详情，底部再看这一年的记录和全部历史。</p>
        </div>
        <div class="hero-facts">
          <article v-for="fact in overviewFacts" :key="fact.label" class="overview-card">
            <span>{{ fact.label }}</span>
            <strong>{{ fact.value }}</strong>
            <p>{{ fact.detail }}</p>
          </article>
        </div>
      </header>

      <section v-if="!isLoggedIn" class="panel login-tip">
        <strong>登录后才能生成完整的模考主线</strong>
        <p>登录后会保存你的整卷进度、历史记录、结果报告和复盘状态，年份主线也会从这里开始累积。</p>
        <button type="button" class="btn secondary" @click="emit('require-login')">立即登录</button>
      </section>

      <template v-else>
        <section class="campaign-layout">
          <aside class="panel year-rail">
            <div class="section-copy">
              <span class="eyebrow soft">年份主线</span>
              <h3>按年份推进整卷复习</h3>
              <p>先选年份，再在右侧看这一年的状态、建议和进入入口。</p>
            </div>

            <div class="year-rail-list">
              <button
                v-for="item in yearCards"
                :key="item.year"
                type="button"
                class="year-card year-chip"
                :class="[item.status.tone, { selected: item.year === selectedYear }]"
                @click="emit('update:selectedYear', item.year)"
              >
                <div class="year-card-head">
                  <div>
                    <strong>{{ item.year }}</strong>
                    <p>{{ item.attemptText }}</p>
                  </div>
                  <span class="pill" :class="item.status.tone">{{ item.status.label }}</span>
                </div>

                <div class="year-card-score">{{ item.mainScore }}</div>

                <div class="year-card-meta">
                  <span>平均 {{ item.averageScore }}</span>
                  <span>最高 {{ item.bestScore }}</span>
                </div>

                <div class="year-card-footer">
                  <span>趋势</span>
                  <strong :class="`trend-${item.trendClass}`">{{ item.trendText }}</strong>
                </div>
              </button>
            </div>
          </aside>

          <section class="panel year-focus">
            <div class="focus-top">
              <div class="focus-copy">
                <span class="eyebrow soft">当前年份</span>
                <h3>{{ selectedYear }} 年整卷主线</h3>
                <p>{{ selectedYearSummary }}</p>
              </div>
              <div class="focus-tags">
                <span v-if="recommendation.year === selectedYear" class="pill blue">当前推荐</span>
                <span v-if="weakestYear?.year === selectedYear" class="pill orange">当前最弱</span>
                <span v-if="fastestYear?.year === selectedYear && fastestYear?.stats?.trendDelta > 0" class="pill green">提升最快</span>
              </div>
            </div>

            <article class="recommendation-card">
              <div>
                <span class="eyebrow soft">下一步建议</span>
                <h4>{{ recommendation.title }}</h4>
                <p>{{ recommendation.reason }}</p>
              </div>
              <div class="actions">
                <button type="button" class="btn primary" :disabled="creating" @click="handleRecommendation">
                  {{ creating ? '正在创建考试...' : recommendation.actionLabel }}
                </button>
                <button
                  v-if="recommendation.year !== selectedYear"
                  type="button"
                  class="btn secondary"
                  @click="emit('update:selectedYear', recommendation.year)"
                >
                  切到推荐年份
                </button>
              </div>
            </article>

            <div v-if="currentSessionLoading" class="state slim">正在检查未完成考试...</div>
            <div v-else-if="currentSessionErrorText" class="state error slim"><strong>继续作答入口暂时不可用</strong><p>{{ currentSessionErrorText }}</p></div>
            <article v-else-if="currentSession?.id" class="current-session-card">
              <div>
                <strong>{{ currentSession.year }} 年整卷模拟</strong>
                <p>已作答 {{ formatMinutesLong(currentSession.usedMinutes) }}，继续进入会恢复答题卡和剩余时间。</p>
              </div>
              <div class="actions compact">
                <button type="button" class="btn secondary" @click="continueCurrentExam">继续考试</button>
                <button
                  v-if="currentSession.year !== selectedYear"
                  type="button"
                  class="btn ghost"
                  @click="emit('update:selectedYear', currentSession.year)"
                >
                  切到 {{ currentSession.year }} 年
                </button>
              </div>
            </article>

            <div class="focus-actions">
              <button type="button" class="btn primary" :disabled="creating || !selectedYearCard" @click="handlePrimaryAction">
                {{ creating ? '正在创建考试...' : primaryActionLabel }}
              </button>
              <button
                v-if="currentSession?.id && currentSession.year !== selectedYear"
                type="button"
                class="btn secondary"
                @click="continueCurrentExam"
              >
                继续未完成考试
              </button>
            </div>

            <p v-if="actionErrorText" class="error-text">{{ actionErrorText }}</p>

            <div v-if="statsLoading && !analyticsReady" class="state">正在整理年份主线数据...</div>
            <div v-else-if="statsErrorText && !analyticsReady" class="state error">
              <strong>年份主线暂时不可用</strong>
              <p>{{ statsErrorText }}</p>
            </div>
            <div v-else class="focus-metrics">
              <article v-for="item in selectedYearMetrics" :key="item.label" class="metric-card">
                <span>{{ item.label }}</span>
                <strong>{{ item.value }}</strong>
                <p>{{ item.detail }}</p>
              </article>
            </div>
          </section>
        </section>
        <section class="history-layout">
          <article class="panel history-panel">
            <div class="section-copy">
              <span class="eyebrow soft">年份记录</span>
              <h3>{{ selectedYear }} 年时间线</h3>
              <p>按时间回看这一年的整卷记录，适合复盘同一年里分数和状态的变化。</p>
            </div>

            <div v-if="historyLoading" class="state">正在加载年份记录...</div>
            <div v-else-if="historyErrorText" class="state error">
              <strong>年份记录暂时不可用</strong>
              <p>{{ historyErrorText }}</p>
              <button type="button" class="btn secondary" @click="loadHistory">重新获取</button>
            </div>
            <div v-else-if="selectedYearHistoryRows.length" class="history-list">
              <article v-for="item in selectedYearHistoryRows" :key="item.id" class="history-item">
                <div><strong>{{ item.year }} 年整卷模拟</strong><p>{{ formatDateTime(item.submittedAt || item.startedAt) }}</p></div>
                <div><span>状态</span><strong>{{ item.status === 'in_progress' ? '进行中' : item.status === 'expired' ? '超时' : '已完成' }}</strong></div>
                <div><span>客观题</span><strong>{{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</strong></div>
                <div><span>主观题</span><strong>{{ `${item.subjectiveAnsweredCount}/${item.subjectiveTotalCount}` }}</strong></div>
                <div><span>耗时</span><strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong></div>
                <div class="actions compact">
                  <button v-if="item.status === 'in_progress'" type="button" class="btn primary small" @click="openHistoryResult(item)">继续作答</button>
                  <template v-else>
                    <button type="button" class="btn secondary small" @click="openHistoryResult(item)">查看报告</button>
                    <button type="button" class="btn ghost small" @click="openHistoryReview(item)">进入复盘</button>
                  </template>
                </div>
              </article>
            </div>
            <div v-else class="state">这一年还没有模考记录，先完成第一场整卷模拟。</div>
          </article>

          <article class="panel history-panel secondary-history">
            <div class="section-copy">
              <span class="eyebrow soft">全部记录</span>
              <h3>最近整卷记录</h3>
              <p>把其他年份的最近记录收在这里，方便横向对照当前主线。</p>
            </div>

            <div v-if="historyLoading" class="state">正在加载全部记录...</div>
            <div v-else-if="historyErrorText" class="state error">
              <strong>历史记录暂时不可用</strong>
              <p>{{ historyErrorText }}</p>
              <button type="button" class="btn secondary" @click="loadHistory">重新获取</button>
            </div>
            <div v-else-if="historyRows.length" class="history-list compact-list">
              <article v-for="item in recentOtherHistoryRows.length ? recentOtherHistoryRows : historyRows" :key="item.id" class="history-item compact-history-item">
                <div><strong>{{ item.year }} 年整卷模拟</strong><p>{{ formatDateTime(item.submittedAt || item.startedAt) }}</p></div>
                <div><span>客观题</span><strong>{{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</strong></div>
                <div><span>耗时</span><strong>{{ formatMinutesCompact(item.usedMinutes) }}</strong></div>
                <div class="actions compact">
                  <button v-if="item.status === 'in_progress'" type="button" class="btn primary small" @click="openHistoryResult(item)">继续作答</button>
                  <template v-else>
                    <button type="button" class="btn secondary small" @click="openHistoryResult(item)">查看报告</button>
                    <button type="button" class="btn ghost small" @click="openHistoryReview(item)">进入复盘</button>
                  </template>
                </div>
              </article>
            </div>
            <div v-else class="state">还没有模考记录，先开始第一场整卷模拟。</div>
          </article>
        </section>
      </template>
    </template>
  </section>
</template>

<style scoped>
.mock-exam-view {
  display: grid;
  gap: 1rem;
}

.panel,
.year-card,
.state,
.current-session-card,
.history-item,
.overview-card,
.metric-card,
.recommendation-card {
  border: 1px solid #dbe3ee;
  border-radius: 24px;
  background: #ffffff;
}

.panel {
  padding: 1rem 1.05rem;
  display: grid;
  gap: 0.95rem;
}

.hero {
  grid-template-columns: minmax(0, 1.08fr) minmax(320px, 0.92fr);
  gap: 1rem;
  background:
    radial-gradient(circle at top left, rgba(15, 118, 110, 0.12), transparent 34%),
    radial-gradient(circle at right center, rgba(37, 99, 235, 0.1), transparent 28%),
    linear-gradient(180deg, #fffef8 0%, #f8fbff 100%);
}

.hero-copy h2,
.section-copy h3,
.focus-copy h3 {
  margin: 0.42rem 0 0;
  color: #0f172a;
}

.hero-copy p,
.section-copy p,
.focus-copy p,
.recommendation-card p,
.state p,
.history-item p,
.metric-card p,
.overview-card p,
.year-card p,
.login-tip p {
  margin: 0.34rem 0 0;
  color: #475569;
  line-height: 1.68;
}

.eyebrow,
.pill {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 800;
}

.eyebrow {
  padding: 0.28rem 0.58rem;
  background: #eef2ff;
  color: #4338ca;
}

.eyebrow.soft {
  background: #f8fafc;
  color: #475569;
}

.pill {
  padding: 0.28rem 0.62rem;
  border: 1px solid #dbe3ee;
  background: #f8fafc;
  color: #64748b;
}

.pill.blue {
  border-color: #bfdbfe;
  background: #eff6ff;
  color: #1d4ed8;
}

.pill.orange,
.year-card.warning .pill {
  border-color: #fed7aa;
  background: #fff7ed;
  color: #c2410c;
}

.pill.green,
.year-card.good .pill {
  border-color: #bbf7d0;
  background: #f0fdf4;
  color: #15803d;
}

.year-card.alert .pill {
  border-color: #fecaca;
  background: #fff7f7;
  color: #b91c1c;
}

.year-card.fresh .pill {
  border-color: #c7d2fe;
  background: #eef2ff;
  color: #4338ca;
}

.year-card.stable .pill {
  border-color: #dbeafe;
  background: #f8fbff;
  color: #2563eb;
}

.year-card.active .pill {
  border-color: #99f6e4;
  background: #f0fdfa;
  color: #0f766e;
}

.year-card.idle .pill {
  border-color: #e2e8f0;
  background: #f8fafc;
  color: #64748b;
}

.hero-facts,
.focus-metrics {
  display: grid;
  gap: 0.75rem;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.overview-card,
.metric-card {
  padding: 0.95rem 1rem;
  display: grid;
  gap: 0.24rem;
  background: linear-gradient(180deg, #ffffff 0%, #fbfdff 100%);
}

.overview-card span,
.metric-card span,
.history-item span {
  color: #64748b;
  font-size: 0.75rem;
  font-weight: 700;
}

.overview-card strong,
.metric-card strong {
  color: #0f172a;
  font-size: 1.5rem;
  line-height: 1.04;
}

.campaign-layout {
  display: grid;
  grid-template-columns: minmax(260px, 320px) minmax(0, 1fr);
  gap: 1rem;
  align-items: start;
}

.year-rail {
  position: sticky;
  top: 0.4rem;
}

.year-rail-list {
  display: grid;
  gap: 0.8rem;
}

.year-card {
  padding: 0.95rem;
  display: grid;
  gap: 0.72rem;
  text-align: left;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.03);
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.year-card:hover {
  transform: translateY(-1px);
  box-shadow: 0 14px 24px rgba(15, 23, 42, 0.07);
}

.year-card.selected {
  border-color: #0f766e;
  box-shadow: 0 16px 28px rgba(15, 118, 110, 0.12);
  background:
    radial-gradient(circle at top left, rgba(20, 184, 166, 0.08), transparent 42%),
    linear-gradient(180deg, #f8fffe 0%, #ffffff 100%);
}

.year-card.warning {
  border-color: #fdba74;
}

.year-card.good {
  border-color: #86efac;
}

.year-card.alert {
  border-color: #fca5a5;
}

.year-card.fresh {
  border-color: #c7d2fe;
}

.year-card.stable {
  border-color: #bfdbfe;
}

.year-card.active {
  border-color: #5eead4;
}

.year-card.idle {
  background: linear-gradient(180deg, #fcfcfd 0%, #f8fafc 100%);
  border-style: dashed;
}

.year-card-head,
.focus-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
}

.year-card-head strong {
  color: #0f172a;
  font-size: 1.22rem;
  line-height: 1;
}

.year-card-score {
  color: #0f172a;
  font-size: clamp(2rem, 2.2vw, 2.6rem);
  line-height: 0.94;
  font-weight: 900;
  letter-spacing: -0.03em;
}

.year-card-meta,
.year-card-footer,
.focus-actions,
.actions,
.focus-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
}

.year-card-meta,
.year-card-footer {
  align-items: center;
  justify-content: space-between;
  padding-top: 0.72rem;
  border-top: 1px solid #e2e8f0;
  color: #64748b;
  font-size: 0.82rem;
}

.year-card-footer strong {
  font-weight: 800;
}

.year-focus {
  gap: 1rem;
}

.recommendation-card {
  padding: 1rem 1.05rem;
  display: grid;
  gap: 0.85rem;
  background:
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.35), transparent 32%),
    linear-gradient(180deg, #f8fbff 0%, #ffffff 100%);
}

.recommendation-card h4 {
  margin: 0.38rem 0 0;
  color: #0f172a;
  font-size: 1.1rem;
}

.current-session-card,
.state {
  padding: 0.9rem 0.95rem;
  background: #f8fafc;
}

.current-session-card {
  display: grid;
  gap: 0.7rem;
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

.history-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(320px, 0.92fr);
  gap: 1rem;
}

.history-list {
  display: grid;
  gap: 0.7rem;
}

.history-item {
  padding: 0.86rem 0.92rem;
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) repeat(4, minmax(82px, auto)) auto;
  gap: 0.72rem;
  align-items: center;
  background: #f8fafc;
}

.compact-list .history-item {
  grid-template-columns: minmax(0, 1.15fr) repeat(2, minmax(82px, auto)) auto;
}

.btn {
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 800;
  cursor: pointer;
  padding: 0.56rem 0.9rem;
}

.btn.primary {
  border: 1px solid #0f766e;
  background: linear-gradient(180deg, #0f766e 0%, #0b5f59 100%);
  color: #fff;
  box-shadow: 0 10px 18px rgba(15, 118, 110, 0.16);
}

.btn.secondary {
  border: 1px solid #dbe3ee;
  background: #fff;
  color: #0f172a;
}

.btn.ghost {
  border: 1px solid #cbd5e1;
  background: #f8fafc;
  color: #334155;
}

.btn.small {
  padding: 0.42rem 0.75rem;
  font-size: 0.76rem;
}

.btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  box-shadow: none;
}

.trend-up {
  color: #15803d;
}

.trend-down {
  color: #b91c1c;
}

.trend-flat {
  color: #64748b;
}

@media (max-width: 1280px) {
  .hero,
  .campaign-layout,
  .history-layout {
    grid-template-columns: 1fr;
  }

  .year-rail {
    position: static;
  }
}

@media (max-width: 920px) {
  .hero-facts,
  .focus-metrics {
    grid-template-columns: 1fr;
  }

  .history-item,
  .compact-list .history-item {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .history-item .actions {
    grid-column: 1 / -1;
  }
}

@media (max-width: 720px) {
  .year-card-head,
  .focus-top {
    flex-direction: column;
    align-items: flex-start;
  }

  .year-card-meta,
  .year-card-footer {
    flex-direction: column;
    align-items: flex-start;
  }

  .history-item,
  .compact-list .history-item {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .actions > *,
  .focus-actions > * {
    width: 100%;
    justify-content: center;
  }
}
</style>
