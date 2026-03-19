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
const detailTab = ref('years')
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

const overall = computed(() => statsPayload.value?.overall || emptyOverall)
const yearStatsMap = computed(() => {
  const map = new Map()
  for (const item of statsPayload.value?.years || []) map.set(Number(item.year), item)
  return map
})
const historyRows = computed(() => historyItems.value.slice(0, 8))
const analyticsReady = computed(() => Boolean(statsPayload.value))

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

function statusForYear(stats) {
  if (!stats) return { label: '未开始', tone: 'idle' }
  if (stats.attemptCount === 1) return { label: '首轮完成', tone: 'fresh' }
  if (stats.averageObjectiveScore <= overall.value.averageObjectiveScore - 5) return { label: '待提升', tone: 'warning' }
  if (stats.trendDelta >= 5) return { label: '进步明显', tone: 'good' }
  if (stats.trendDelta <= -5) return { label: '最近回落', tone: 'alert' }
  return { label: '稳定', tone: 'stable' }
}

const yearCards = computed(() =>
  props.years.map((year) => {
    const stats = yearStatsMap.value.get(Number(year)) || null
    const practiceLevel = !stats ? 'unstarted' : stats.attemptCount >= 2 ? 'multi' : 'single'
    return {
      year,
      stats,
      status: statusForYear(stats),
      practiceLevel,
      mainScore: stats ? formatScore(stats.latestObjectiveScore, stats.latestObjectiveTotalScore) : '--',
      averageScore: stats ? `${stats.averageObjectiveScore}` : '--',
      bestScore: stats ? formatScore(stats.bestObjectiveScore, stats.bestObjectiveTotalScore) : '--',
      trendText: stats ? formatDelta(stats.trendDelta) : '—',
      trendClass: trendTone(stats?.trendDelta)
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
      title: `优先继续 ${currentSession.value.year} 年模拟`,
      reason: '这场考试还没结束，先完成它，数据和复盘链路才会完整。',
      action: 'resume',
      actionLabel: '继续当前模考',
      year: currentSession.value.year
    }
  }
  if (weakestYear.value?.stats) {
    const gap = Math.max(overall.value.averageObjectiveScore - weakestYear.value.stats.averageObjectiveScore, 0).toFixed(1)
    return {
      title: `下一步建议刷 ${weakestYear.value.year} 年真题`,
      reason: `${weakestYear.value.year} 年客观均分 ${weakestYear.value.stats.averageObjectiveScore}，比整体均分低 ${gap} 分。`,
      action: 'start',
      actionLabel: `按推荐开始 ${weakestYear.value.year} 年模拟`,
      year: weakestYear.value.year
    }
  }
  const unstarted = yearCards.value.find((item) => !item.stats)
  if (unstarted) {
    return {
      title: `补上 ${unstarted.year} 年首轮模拟`,
      reason: '这一年还没有完整模考记录，先建立基线，后续趋势才看得准。',
      action: 'start',
      actionLabel: `按推荐开始 ${unstarted.year} 年模拟`,
      year: unstarted.year
    }
  }
  return {
    title: `继续 ${props.selectedYear} 年的整卷节奏`,
    reason: '当前没有未完成考试，也没有明显掉队的年份，可以按计划继续练。',
    action: 'start',
    actionLabel: `按推荐开始 ${props.selectedYear} 年模拟`,
    year: props.selectedYear
  }
})

const recommendedYearCard = computed(() => {
  const targetYear = Number(recommendation.value?.year || 0)
  return yearCards.value.find((item) => item.year === targetYear) || null
})

const spotlightCards = computed(() => {
  const ordered = []
  const seen = new Set()
  const pushCard = (key, item, badge, title) => {
    if (!item || seen.has(item.year)) return
    seen.add(item.year)
    ordered.push({ key, item, badge, title })
  }
  pushCard('recommended', recommendedYearCard.value, '推荐优先', '下一步优先处理')
  pushCard('weakest', weakestYear.value, '最弱年份', '当前最需要补的年份')
  if ((fastestYear.value?.stats?.trendDelta || 0) > 0) {
    pushCard('fastest', fastestYear.value, '进步最快', '当前提升最明显')
  }
  return ordered
})

const spotlightYearSet = computed(() => new Set(spotlightCards.value.map((entry) => entry.item.year)))
const repeatedYearCards = computed(() =>
  yearCards.value.filter((item) => item.practiceLevel === 'multi' && !spotlightYearSet.value.has(item.year))
)
const singleYearCards = computed(() => yearCards.value.filter((item) => item.practiceLevel === 'single'))
const unstartedYearCards = computed(() => yearCards.value.filter((item) => item.practiceLevel === 'unstarted'))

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
        <span class="eyebrow">模拟考试 Dashboard</span>
        <h2>用整卷真题管理整个复习周期，而不是只看单场结果</h2>
        <p>这里优先告诉你下一步该刷哪一年、哪场该继续。整体水平已经挪到个人资料里的模考概览。</p>
      </header>

      <section v-if="!isLoggedIn" class="panel login-tip">
        <strong>登录后才能生成完整的模考档案</strong>
        <p>登录后会保存你的历次模考、答题进度、报告和复盘记录，这个 dashboard 才会开始累积。</p>
        <button type="button" class="btn secondary" @click="emit('require-login')">立即登录</button>
      </section>

      <template v-else>
        <section class="dashboard-row">
          <article class="panel">
            <div class="head">
              <div>
                <span class="eyebrow soft">推荐行动</span>
                <h3>{{ recommendation.title }}</h3>
              </div>
              <div class="inline-tags">
                <span v-if="weakestYear" class="pill orange">最弱 {{ weakestYear.year }}</span>
                <span v-if="fastestYear?.stats?.trendDelta > 0" class="pill green">提升最快 {{ fastestYear.year }}</span>
              </div>
            </div>
            <p class="key-text">{{ recommendation.reason }}</p>
            <div class="actions">
              <button type="button" class="btn primary" :disabled="creating" @click="handleRecommendation">{{ creating ? '正在创建考试...' : recommendation.actionLabel }}</button>
              <button type="button" class="btn secondary" @click="emit('update:selectedYear', recommendation.year)">切到推荐年份</button>
            </div>
            <p v-if="actionErrorText" class="error-text">{{ actionErrorText }}</p>
          </article>

          <article class="panel">
            <div class="head"><div><span class="eyebrow soft">快速开始</span><h3>切换年份并进入下一场</h3></div></div>
            <div class="year-chip-group">
              <button v-for="year in years" :key="year" type="button" class="year-chip" :class="{ active: year === selectedYear }" @click="emit('update:selectedYear', year)">{{ year }}</button>
            </div>
            <div class="actions">
              <button type="button" class="btn primary" :disabled="creating || !years.length" @click="startExam(selectedYear)">{{ creating ? '正在创建考试...' : `开始 ${selectedYear} 年模拟` }}</button>
              <button v-if="currentSession?.id" type="button" class="btn secondary" @click="continueCurrentExam">继续未完成考试</button>
            </div>
            <div v-if="currentSessionLoading" class="state slim">正在检查未完成考试...</div>
            <div v-else-if="currentSessionErrorText" class="state error slim"><strong>继续作答入口暂时不可用</strong><p>{{ currentSessionErrorText }}</p></div>
            <div v-else-if="currentSession?.id" class="current-session-card">
              <strong>{{ currentSession.year }} 年整卷模拟</strong>
              <p>已作答 {{ formatMinutesLong(currentSession.usedMinutes) }}，继续进入会恢复答题卡和剩余时间。</p>
              <button type="button" class="btn secondary" @click="continueCurrentExam">继续考试</button>
            </div>
            <div v-else class="state slim">当前没有未完成考试，可以直接开始下一场。</div>
          </article>
        </section>

        <section class="panel detail-panel">
          <div class="head">
            <div><span class="eyebrow soft">详情区</span><h3>需要时再展开看年份表现和历史记录</h3></div>
          </div>

          <div class="detail-tabs" role="tablist" aria-label="模拟考试详情切换">
            <button type="button" class="detail-tab" :class="{ active: detailTab === 'years' }" @click="detailTab = 'years'">年份表现</button>
            <button type="button" class="detail-tab" :class="{ active: detailTab === 'history' }" @click="detailTab = 'history'">历史记录</button>
          </div>

          <section v-if="detailTab === 'years'" class="detail-section">
            <div class="section-subhead">
              <div><strong>年份成绩墙</strong><p>一眼看出哪一年最弱、哪一年提升最快</p></div>
              <div class="inline-tags">
                <span v-if="weakestYear" class="pill orange">最弱 {{ weakestYear.year }}</span>
                <span v-if="fastestYear?.stats?.trendDelta > 0" class="pill green">提升最快 {{ fastestYear.year }}</span>
              </div>
            </div>
            <div v-if="statsLoading && !analyticsReady" class="state">正在生成年份成绩墙...</div>
            <div v-else-if="statsErrorText && !analyticsReady" class="state error"><strong>年份成绩墙暂时不可用</strong><p>{{ statsErrorText }}</p></div>
            <div v-else class="year-wall-stack">
              <section v-if="spotlightCards.length" class="year-group spotlight-group">
                <div class="group-head">
                  <strong>重点年份</strong>
                  <span>先看推荐优先、最弱和进步最快</span>
                </div>
                <div class="spotlight-grid">
                  <article v-for="entry in spotlightCards" :key="entry.key" class="year-card spotlight" :class="[entry.item.status.tone, { selected: entry.item.year === selectedYear }]">
                    <div class="year-head">
                      <div>
                        <span class="spotlight-label">{{ entry.badge }}</span>
                        <strong>{{ entry.item.year }}</strong>
                        <p>{{ entry.title }}</p>
                      </div>
                      <span class="pill" :class="entry.item.status.tone">{{ entry.item.status.label }}</span>
                    </div>
                    <div class="main-score">{{ entry.item.mainScore }}</div>
                    <div class="secondary-line">
                      <span>平均 {{ entry.item.averageScore }}</span>
                      <span>最高 {{ entry.item.bestScore }}</span>
                    </div>
                    <div class="trend-line">
                      <span>趋势</span>
                      <strong :class="`trend-${entry.item.trendClass}`">{{ entry.item.trendText }}</strong>
                    </div>
                    <div class="actions compact">
                      <button type="button" class="btn secondary small" @click="emit('update:selectedYear', entry.item.year)">切到此年份</button>
                      <button type="button" class="btn ghost small" @click="startExam(entry.item.year)">开始练习</button>
                    </div>
                  </article>
                </div>
              </section>

              <section v-if="repeatedYearCards.length" class="year-group">
                <div class="group-head">
                  <strong>已多次练习（重点）</strong>
                  <span>信息最完整，适合比较稳定性和短期变化</span>
                </div>
                <div class="year-wall repeated">
                  <article v-for="item in repeatedYearCards" :key="item.year" class="year-card" :class="[item.status.tone, { selected: item.year === selectedYear }]">
                    <div class="year-head">
                      <div><strong>{{ item.year }}</strong><p>{{ item.stats.attemptCount }} 次模拟</p></div>
                      <span class="pill" :class="item.status.tone">{{ item.status.label }}</span>
                    </div>
                    <div class="main-score">{{ item.mainScore }}</div>
                    <div class="secondary-line">
                      <span>平均 {{ item.averageScore }}</span>
                      <span>最高 {{ item.bestScore }}</span>
                    </div>
                    <div class="trend-line">
                      <span>趋势</span>
                      <strong :class="`trend-${item.trendClass}`">{{ item.trendText }}</strong>
                    </div>
                    <div class="actions compact">
                      <button type="button" class="btn secondary small" @click="emit('update:selectedYear', item.year)">切到此年份</button>
                      <button type="button" class="btn ghost small" @click="startExam(item.year)">再做一场</button>
                    </div>
                  </article>
                </div>
              </section>

              <section v-if="singleYearCards.length" class="year-group">
                <div class="group-head">
                  <strong>少量练习（次重点）</strong>
                  <span>先看首轮结果，再决定是否继续强化</span>
                </div>
                <div class="year-wall single">
                  <article v-for="item in singleYearCards" :key="item.year" class="year-card single" :class="[item.status.tone, { selected: item.year === selectedYear }]">
                    <div class="year-head">
                      <div><strong>{{ item.year }}</strong><p>首轮成绩</p></div>
                      <span class="pill" :class="item.status.tone">{{ item.status.label }}</span>
                    </div>
                    <div class="main-score">{{ item.mainScore }}</div>
                    <div class="secondary-line">
                      <span>平均 {{ item.averageScore }}</span>
                      <span>最高 {{ item.bestScore }}</span>
                    </div>
                    <div class="trend-line">
                      <span>趋势</span>
                      <strong class="trend-flat">待观察</strong>
                    </div>
                    <div class="actions compact">
                      <button type="button" class="btn secondary small" @click="emit('update:selectedYear', item.year)">切到此年份</button>
                      <button type="button" class="btn ghost small" @click="startExam(item.year)">再做一场</button>
                    </div>
                  </article>
                </div>
              </section>

              <section v-if="unstartedYearCards.length" class="year-group">
                <div class="group-head">
                  <strong>未开始（极简）</strong>
                  <span>极简展示，优先补基线</span>
                </div>
                <div class="year-wall unstarted">
                  <article v-for="item in unstartedYearCards" :key="item.year" class="year-card unstarted" :class="{ selected: item.year === selectedYear }">
                    <div class="year-head">
                      <div><strong>{{ item.year }}</strong><p>尚未建立基线</p></div>
                      <span class="pill idle">未开始</span>
                    </div>
                    <div class="main-score muted">--</div>
                    <div class="secondary-line">
                      <span>平均 --</span>
                      <span>最高 --</span>
                    </div>
                    <div class="trend-line">
                      <span>趋势</span>
                      <strong class="trend-flat">未记录</strong>
                    </div>
                    <div class="actions compact">
                      <button type="button" class="btn ghost small" @click="startExam(item.year)">开始首轮</button>
                    </div>
                  </article>
                </div>
              </section>
            </div>
          </section>

          <section v-else class="detail-section">
            <div class="section-subhead">
              <div><strong>历史考试记录</strong><p>查看报告、复盘或继续作答</p></div>
              <span class="pill">{{ historyRows.length }} 条</span>
            </div>
            <div v-if="historyLoading" class="state">正在加载历史记录...</div>
            <div v-else-if="historyErrorText" class="state error"><strong>历史记录暂时不可用</strong><p>{{ historyErrorText }}</p><button type="button" class="btn secondary" @click="loadHistory">重新获取</button></div>
            <div v-else-if="historyRows.length" class="history-list">
              <article v-for="item in historyRows" :key="item.id" class="history-item">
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
            <div v-else class="state">还没有模考记录，先开始第一场整卷模拟。</div>
          </section>
        </section>
      </template>
    </template>
  </section>
</template>

<style scoped>
.mock-exam-view { display: grid; gap: 1rem; }
.panel, .card, .year-card, .history-item, .state, .current-session-card {
  border: 1px solid #dbe3ee;
  border-radius: 22px;
  background: #fff;
}
.panel { padding: 1rem 1.05rem; display: grid; gap: .9rem; }
.hero {
  background:
    radial-gradient(circle at top left, rgba(37, 99, 235, .11), transparent 34%),
    linear-gradient(180deg, #fff 0%, #f8fbff 100%);
}
.eyebrow, .pill {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  font-size: .74rem;
  font-weight: 800;
}
.eyebrow { padding: .26rem .56rem; background: #eff6ff; color: #1d4ed8; }
.eyebrow.soft { background: #f8fafc; color: #475569; }
.hero h2, .head h3 { margin: .4rem 0 0; color: #0f172a; }
.hero p, .state p, .login-tip p, .key-text, .year-head p, .history-item p {
  margin: .32rem 0 0;
  color: #475569;
  line-height: 1.6;
}
.head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: .8rem;
}
.pill {
  padding: .28rem .62rem;
  border: 1px solid #dbe3ee;
  background: #f8fafc;
  color: #64748b;
}
.pill.blue { border-color: #bfdbfe; background: #eff6ff; color: #1d4ed8; }
.pill.orange, .year-card.warning .pill { border-color: #fed7aa; background: #fff7ed; color: #c2410c; }
.pill.green, .year-card.good .pill { border-color: #bbf7d0; background: #f0fdf4; color: #15803d; }
.year-card.alert .pill { border-color: #fecaca; background: #fff7f7; color: #b91c1c; }
.year-card.fresh .pill { border-color: #c7d2fe; background: #eef2ff; color: #4338ca; }
.year-card.stable .pill { border-color: #dbeafe; background: #f8fbff; color: #2563eb; }
.year-card.idle .pill { border-color: #e2e8f0; background: #f8fafc; color: #64748b; }

.overview-grid { display: grid; gap: .8rem; grid-template-columns: repeat(5, minmax(0, 1fr)); }
.card {
  padding: .95rem 1rem;
  display: grid;
  gap: .25rem;
  background: linear-gradient(180deg, #fff 0%, #f8fbff 100%);
}
.card.accent { border-color: #bfdbfe; background: linear-gradient(180deg, #eff6ff 0%, #fff 100%); }
.card small, .history-item span {
  color: #64748b;
  font-size: .74rem;
  font-weight: 700;
}
.card strong { color: #0f172a; font-size: 1.48rem; line-height: 1.05; }
.card p { margin: 0; color: #475569; font-size: .82rem; line-height: 1.55; }

.dashboard-row { display: grid; grid-template-columns: minmax(0, 1.18fr) minmax(320px, .92fr); gap: 1rem; }
.detail-panel { gap: 1rem; }
.detail-tabs { display: flex; flex-wrap: wrap; gap: .55rem; }
.detail-tab {
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: #fff;
  color: #475569;
  padding: .48rem .82rem;
  font-size: .82rem;
  font-weight: 800;
  cursor: pointer;
}
.detail-tab.active { border-color: #2563eb; background: #eff6ff; color: #1d4ed8; }
.detail-section { display: grid; gap: .9rem; }
.section-subhead {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: .8rem;
}
.section-subhead strong { color: #0f172a; font-size: 1rem; }
.section-subhead p { margin: .24rem 0 0; color: #64748b; font-size: .82rem; }
.inline-tags, .actions, .year-chip-group {
  display: flex;
  flex-wrap: wrap;
  gap: .55rem;
}

.btn {
  border-radius: 999px;
  font-size: .82rem;
  font-weight: 800;
  cursor: pointer;
  padding: .56rem .9rem;
}
.btn.primary { border: 1px solid #2563eb; background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%); color: #fff; }
.btn.secondary { border: 1px solid #dbe3ee; background: #fff; color: #0f172a; }
.btn.ghost { border: 1px solid #cbd5e1; background: #f8fafc; color: #334155; }
.btn.small { padding: .42rem .75rem; font-size: .76rem; }
.btn:disabled { opacity: .55; cursor: not-allowed; }

.year-chip {
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  background: #fff;
  color: #334155;
  padding: .44rem .78rem;
  font-size: .82rem;
  font-weight: 700;
  cursor: pointer;
}
.year-chip.active { border-color: #2563eb; background: #eff6ff; color: #1d4ed8; }

.state, .current-session-card { padding: .85rem .92rem; background: #f8fafc; }
.state.slim { padding: .75rem .82rem; }
.state.error, .error-text { color: #b91c1c; }
.current-session-card { display: grid; gap: .65rem; }

.year-wall-stack { display: grid; gap: 1rem; }
.year-group {
  display: grid;
  gap: .8rem;
  padding: .95rem;
  border: 1px solid #e2e8f0;
  border-radius: 24px;
  background: linear-gradient(180deg, #fcfdff 0%, #f8fbff 100%);
}
.spotlight-group {
  border-color: #bfdbfe;
  background:
    radial-gradient(circle at top left, rgba(59, 130, 246, .08), transparent 36%),
    linear-gradient(180deg, #f8fbff 0%, #eff6ff 100%);
}
.group-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: .7rem;
}
.group-head strong { color: #0f172a; font-size: 1rem; }
.group-head span { color: #64748b; font-size: .8rem; }

.spotlight-grid,
.year-wall { display: grid; gap: .85rem; }
.spotlight-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.year-wall.repeated { grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }
.year-wall.single { grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); }
.year-wall.unstarted { grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); }

.year-card {
  padding: .95rem;
  display: grid;
  gap: .72rem;
  background: linear-gradient(180deg, #fff 0%, #f8fbff 100%);
  box-shadow: 0 8px 18px rgba(15, 23, 42, .03);
}
.year-card.selected {
  border-color: #93c5fd;
  box-shadow: 0 14px 28px rgba(37, 99, 235, .11);
}
.year-card.spotlight {
  padding: 1rem;
  border-color: #bfdbfe;
  background:
    linear-gradient(180deg, rgba(239, 246, 255, .9) 0%, rgba(255, 255, 255, .98) 100%);
}
.year-card.single {
  background: linear-gradient(180deg, #fff 0%, #fbfcff 100%);
}
.year-card.unstarted {
  background: linear-gradient(180deg, #fcfcfd 0%, #f8fafc 100%);
  border-style: dashed;
}
.year-card.warning { border-color: #fdba74; }
.year-card.good { border-color: #86efac; }
.year-card.alert { border-color: #fca5a5; }
.year-card.fresh { border-color: #c7d2fe; }
.year-card.stable { border-color: #bfdbfe; }

.year-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: .7rem;
}
.year-head strong { color: #0f172a; font-size: 1.18rem; line-height: 1; }
.year-head p { font-size: .8rem; color: #64748b; }

.spotlight-label {
  display: inline-flex;
  align-items: center;
  margin-bottom: .42rem;
  padding: .22rem .48rem;
  border-radius: 999px;
  background: #dbeafe;
  color: #1d4ed8;
  font-size: .72rem;
  font-weight: 800;
}

.main-score {
  color: #0f172a;
  font-size: clamp(2rem, 2.1vw, 2.55rem);
  line-height: .95;
  font-weight: 900;
  letter-spacing: -.03em;
}
.main-score.muted { color: #94a3b8; }

.secondary-line,
.trend-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: .7rem;
  padding-top: .72rem;
  border-top: 1px solid #e2e8f0;
  color: #64748b;
  font-size: .82rem;
}
.secondary-line span:last-child,
.trend-line strong { color: #0f172a; font-weight: 800; }

.history-list { display: grid; gap: .65rem; }
.history-item {
  padding: .82rem .9rem;
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) repeat(4, minmax(82px, auto)) auto;
  gap: .7rem;
  align-items: center;
  background: #f8fafc;
}
.actions.compact { gap: .45rem; }
.trend-up { color: #15803d; }
.trend-down { color: #b91c1c; }
.trend-flat { color: #64748b; }

@media (max-width: 1180px) {
  .overview-grid,
  .dashboard-row,
  .spotlight-grid {
    grid-template-columns: 1fr;
  }
  .year-wall.repeated,
  .year-wall.single,
  .year-wall.unstarted {
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  }
  .history-item { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .history-item .actions { grid-column: 1 / -1; }
}

@media (max-width: 760px) {
  .overview-grid,
  .year-wall.repeated,
  .year-wall.single,
  .year-wall.unstarted,
  .history-item {
    grid-template-columns: 1fr;
  }
  .head,
  .section-subhead,
  .group-head,
  .year-head {
    flex-direction: column;
    align-items: flex-start;
  }
  .secondary-line,
  .trend-line {
    align-items: flex-start;
    flex-direction: column;
  }
}

@media (max-width: 560px) {
  .actions > *,
  .actions.compact > * { width: 100%; justify-content: center; }
}
</style>
