<script setup>
import { computed } from 'vue'

const props = defineProps({
  years: {
    type: Array,
    required: true
  },
  stats: {
    type: Object,
    default: () => null
  },
  loading: {
    type: Boolean,
    default: false
  },
  errorText: {
    type: String,
    default: ''
  },
  onRetry: {
    type: Function,
    default: null
  }
})

const yearStatsMap = computed(() => {
  const map = new Map()
  const items = Array.isArray(props.stats?.years) ? props.stats.years : []
  items.forEach((item) => {
    map.set(Number(item.year), item)
  })
  return map
})

const yearCards = computed(() => {
  return props.years.map((year) => ({
    year,
    stats: yearStatsMap.value.get(Number(year)) || null
  }))
})

const trendItems = computed(() => {
  return Array.isArray(props.stats?.trend) ? props.stats.trend : []
})

function formatDateTime(value) {
  const timestamp = Date.parse(value || '')
  if (!Number.isFinite(timestamp)) return '暂无记录'
  try {
    return new Intl.DateTimeFormat('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    }).format(timestamp)
  } catch {
    return '暂无记录'
  }
}

function formatScore(score, total) {
  if (!total) return `${score}`
  return `${score}/${total}`
}
</script>

<template>
  <section class="exam-stats-panel">
    <div class="panel-head">
      <div>
        <span class="panel-eyebrow">考试统计</span>
        <h3>年份成绩墙和全部真题客观题平均分</h3>
        <p>先把客观题成绩看清楚，再决定接下来优先补哪几年真题。</p>
      </div>
    </div>

    <div v-if="loading" class="stats-state">正在汇总你的整卷模拟成绩...</div>
    <div v-else-if="errorText" class="stats-state error">
      <strong>考试统计加载失败</strong>
      <p>{{ errorText }}</p>
      <button v-if="onRetry" type="button" class="retry-btn" @click="onRetry()">重新获取</button>
    </div>

    <template v-else>
      <div class="stats-summary-grid">
        <article class="summary-card primary">
          <small>全部真题客观题平均分</small>
          <strong>{{ stats?.overall?.averageObjectiveScore ?? 0 }}</strong>
          <p>已结束试卷 {{ stats?.overall?.endedSessionCount ?? 0 }} 场</p>
        </article>

        <article class="summary-card">
          <small>全部真题平均正确率</small>
          <strong>{{ stats?.overall?.averageObjectiveAccuracy ?? 0 }}%</strong>
          <p>包含已交卷和超时交卷的整卷结果</p>
        </article>

        <article class="summary-card">
          <small>最佳客观题成绩</small>
          <strong>{{ formatScore(stats?.overall?.bestObjectiveScore ?? 0, stats?.overall?.bestObjectiveTotalScore ?? 0) }}</strong>
          <p>当前最好的整卷客观题表现</p>
        </article>

        <article class="summary-card">
          <small>最近一次成绩</small>
          <strong>{{ formatScore(stats?.overall?.latestObjectiveScore ?? 0, stats?.overall?.latestObjectiveTotalScore ?? 0) }}</strong>
          <p>
            {{ stats?.overall?.latestYear ? `${stats.overall.latestYear} 年` : '暂未开考' }}
            <span v-if="stats?.overall?.latestSubmittedAt"> · {{ formatDateTime(stats.overall.latestSubmittedAt) }}</span>
          </p>
        </article>
      </div>

      <section class="year-wall">
        <div class="section-head">
          <h4>年份成绩墙</h4>
          <span>每个年份一眼看到最近分数、最高分和平均分</span>
        </div>

        <div class="year-wall-grid">
          <article
            v-for="item in yearCards"
            :key="item.year"
            class="year-score-card"
            :class="{ idle: !item.stats }"
          >
            <header class="year-score-head">
              <strong>{{ item.year }}</strong>
              <span>{{ item.stats ? `${item.stats.attemptCount} 场` : '未开考' }}</span>
            </header>

            <template v-if="item.stats">
              <dl class="year-score-metrics">
                <div>
                  <dt>最近</dt>
                  <dd>{{ formatScore(item.stats.latestObjectiveScore, item.stats.latestObjectiveTotalScore) }}</dd>
                </div>
                <div>
                  <dt>最高</dt>
                  <dd>{{ formatScore(item.stats.bestObjectiveScore, item.stats.bestObjectiveTotalScore) }}</dd>
                </div>
                <div>
                  <dt>平均</dt>
                  <dd>{{ item.stats.averageObjectiveScore }}</dd>
                </div>
              </dl>
              <p class="year-score-meta">
                正确率 {{ item.stats.averageObjectiveAccuracy }}%
                <span v-if="item.stats.latestSubmittedAt"> · {{ formatDateTime(item.stats.latestSubmittedAt) }}</span>
              </p>
            </template>
            <p v-else class="year-score-empty">这一年还没做过整卷模拟。</p>
          </article>
        </div>
      </section>

      <section class="trend-board">
        <div class="section-head">
          <h4>最近成绩趋势</h4>
          <span>最近 8 场整卷模拟</span>
        </div>

        <div v-if="trendItems.length" class="trend-list">
          <article v-for="item in trendItems" :key="item.sessionId" class="trend-item">
            <div>
              <strong>{{ item.year }} 年整卷</strong>
              <p>{{ item.status === 'expired' ? '超时交卷' : '已交卷' }} · {{ formatDateTime(item.submittedAt) }}</p>
            </div>
            <div class="trend-score">
              <span>{{ item.objectiveAccuracy }}%</span>
              <strong>{{ formatScore(item.objectiveScore, item.objectiveTotalScore) }}</strong>
            </div>
          </article>
        </div>
        <div v-else class="stats-state compact">完成第一场模拟考试后，这里会开始累积最近成绩走势。</div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.exam-stats-panel {
  display: grid;
  gap: 0.95rem;
}

.panel-head,
.summary-card,
.year-wall,
.trend-board,
.stats-state {
  border: 1px solid #dbe3ee;
  border-radius: 24px;
  background: #ffffff;
}

.panel-head,
.year-wall,
.trend-board,
.stats-state {
  padding: 1rem 1.08rem;
}

.panel-head {
  background:
    radial-gradient(circle at top right, rgba(20, 184, 166, 0.11), transparent 34%),
    linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
}

.panel-eyebrow {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.28rem 0.58rem;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 0.75rem;
  font-weight: 800;
}

.panel-head h3 {
  margin: 0.42rem 0 0;
  color: #0f172a;
  font-size: 1.12rem;
}

.panel-head p,
.stats-state p {
  margin: 0.34rem 0 0;
  color: #475569;
  line-height: 1.65;
}

.stats-state.error {
  border-color: #fecaca;
  background: #fff7f7;
  color: #b91c1c;
}

.retry-btn {
  margin-top: 0.8rem;
  border: 1px solid #dbe3ee;
  background: #ffffff;
  border-radius: 999px;
  padding: 0.45rem 0.82rem;
  font-size: 0.8rem;
  font-weight: 700;
  cursor: pointer;
}

.stats-state.compact {
  padding: 0.85rem 0.92rem;
  border-radius: 16px;
}

.stats-summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.9rem;
}

.summary-card {
  padding: 1rem 1.05rem;
  display: grid;
  gap: 0.25rem;
}

.summary-card.primary {
  background: linear-gradient(180deg, #effcf9 0%, #ffffff 100%);
  border-color: #99f6e4;
}

.summary-card small {
  color: #64748b;
  font-size: 0.75rem;
  font-weight: 700;
}

.summary-card strong {
  color: #0f172a;
  font-size: 1.5rem;
  line-height: 1.05;
}

.summary-card p {
  margin: 0;
  color: #475569;
  font-size: 0.82rem;
  line-height: 1.6;
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.8rem;
}

.section-head h4 {
  margin: 0;
  color: #0f172a;
  font-size: 0.98rem;
}

.section-head span {
  color: #64748b;
  font-size: 0.8rem;
}

.year-wall-grid {
  margin-top: 0.9rem;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0.75rem;
}

.year-score-card {
  border: 1px solid #dbe3ee;
  border-radius: 20px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
  padding: 0.9rem;
  display: grid;
  gap: 0.75rem;
}

.year-score-card.idle {
  background: #f8fafc;
}

.year-score-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.5rem;
}

.year-score-head strong {
  color: #0f172a;
  font-size: 1.2rem;
}

.year-score-head span {
  color: #64748b;
  font-size: 0.78rem;
}

.year-score-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.5rem;
  margin: 0;
}

.year-score-metrics div {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  background: #ffffff;
  padding: 0.58rem 0.62rem;
}

.year-score-metrics dt {
  color: #64748b;
  font-size: 0.7rem;
}

.year-score-metrics dd {
  margin: 0.22rem 0 0;
  color: #0f172a;
  font-size: 0.98rem;
  font-weight: 800;
}

.year-score-meta,
.year-score-empty {
  margin: 0;
  color: #64748b;
  font-size: 0.8rem;
  line-height: 1.6;
}

.trend-list {
  margin-top: 0.9rem;
  display: grid;
  gap: 0.65rem;
}

.trend-item {
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: #f8fafc;
  padding: 0.82rem 0.9rem;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.7rem;
}

.trend-item strong {
  color: #0f172a;
  font-size: 0.9rem;
}

.trend-item p {
  margin: 0.25rem 0 0;
  color: #64748b;
  font-size: 0.8rem;
}

.trend-score {
  text-align: right;
}

.trend-score span {
  display: block;
  color: #0f766e;
  font-size: 0.78rem;
  font-weight: 700;
}

.trend-score strong {
  display: block;
  margin-top: 0.18rem;
}

@media (max-width: 980px) {
  .stats-summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 700px) {
  .stats-summary-grid {
    grid-template-columns: 1fr;
  }

  .section-head,
  .trend-item {
    flex-direction: column;
    align-items: flex-start;
  }

  .trend-score {
    text-align: left;
  }
}
</style>
