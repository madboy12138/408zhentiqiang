<script setup>
import { computed } from 'vue'
import AnimatedNumber from './AnimatedNumber.vue'

const props = defineProps({
  loading: {
    type: Boolean,
    default: false
  },
  stats: {
    type: Object,
    default: null
  }
})

const STATUS_ITEMS = [
  { key: 'mastered', label: '已掌握', tone: 'tone-mastered' },
  { key: 'fuzzy', label: '需巩固', tone: 'tone-fuzzy' },
  { key: 'unknown', label: '待攻克', tone: 'tone-unknown' },
  { key: 'unmarked', label: '未标记', tone: 'tone-unmarked' }
]

function toNumber(value) {
  const normalized = Number(value || 0)
  return Number.isFinite(normalized) ? normalized : 0
}

function formatPercent(value) {
  const normalized = toNumber(value)
  return Number.isInteger(normalized) ? String(normalized) : normalized.toFixed(1)
}

const overview = computed(() => props.stats?.overview || null)
const subjectItems = computed(() => {
  const items = Array.isArray(props.stats?.subjects) ? props.stats.subjects : []
  return items.filter((item) => toNumber(item?.totalQuestions) > 0)
})

const totalQuestions = computed(() => toNumber(overview.value?.totalQuestions))
const wrongCollectedTotal = computed(() => toNumber(overview.value?.wrongCollected))

const statusDistribution = computed(() => {
  const statuses = overview.value?.statuses || {}
  const total = totalQuestions.value

  return STATUS_ITEMS.map((item) => {
    const count = toNumber(statuses[item.key])
    return {
      ...item,
      count,
      percent: total === 0 ? 0 : (count / total) * 100
    }
  })
})

const taggedQuestionCount = computed(() => {
  return statusDistribution.value
    .filter((item) => item.key !== 'unmarked')
    .reduce((sum, item) => sum + item.count, 0)
})

const taggedRate = computed(() => {
  return totalQuestions.value === 0 ? 0 : (taggedQuestionCount.value / totalQuestions.value) * 100
})

const unstableQuestionCount = computed(() => {
  return statusDistribution.value
    .filter((item) => item.key === 'fuzzy' || item.key === 'unknown')
    .reduce((sum, item) => sum + item.count, 0)
})

const reviewPressureSubject = computed(() => {
  const list = subjectItems.value
    .map((item) => {
      const fuzzyCount = toNumber(item?.statuses?.fuzzy)
      const unknownCount = toNumber(item?.statuses?.unknown)
      const unmarkedCount = toNumber(item?.statuses?.unmarked)
      const wrongCollected = toNumber(item?.wrongCollected)
      return {
        ...item,
        fuzzyCount,
        unknownCount,
        unmarkedCount,
        reviewLoad: wrongCollected + fuzzyCount + unknownCount
      }
    })
    .filter((item) => item.reviewLoad > 0)
    .sort((a, b) => {
      const loadDiff = b.reviewLoad - a.reviewLoad
      if (loadDiff !== 0) return loadDiff
      const wrongBookDiff = toNumber(b?.wrongCollected) - toNumber(a?.wrongCollected)
      if (wrongBookDiff !== 0) return wrongBookDiff
      return toNumber(b?.objectiveErrorRate) - toNumber(a?.objectiveErrorRate)
    })

  return list[0] || null
})

const tagGapSubject = computed(() => {
  const list = subjectItems.value
    .map((item) => ({
      ...item,
      unmarkedCount: toNumber(item?.statuses?.unmarked)
    }))
    .filter((item) => item.unmarkedCount > 0)
    .sort((a, b) => {
      const unmarkedDiff = b.unmarkedCount - a.unmarkedCount
      if (unmarkedDiff !== 0) return unmarkedDiff
      return toNumber(a?.coverageRate) - toNumber(b?.coverageRate)
    })

  return list[0] || null
})

const strongestSubject = computed(() => {
  const list = [...subjectItems.value]
    .filter((item) => toNumber(item?.objectiveSubmittedQuestions) > 0)
    .sort((a, b) => {
      const accuracyDiff = toNumber(b?.objectiveAccuracy) - toNumber(a?.objectiveAccuracy)
      if (accuracyDiff !== 0) return accuracyDiff
      return toNumber(b?.objectiveSubmittedQuestions) - toNumber(a?.objectiveSubmittedQuestions)
    })

  return list[0] || null
})

const stabilitySummary = computed(() => ({
  attemptAccuracy: toNumber(overview.value?.attemptAccuracy),
  objectiveAccuracy: toNumber(overview.value?.objectiveAccuracy),
  objectiveAttemptCount: toNumber(overview.value?.objectiveAttemptCount),
  correctAttempts: toNumber(overview.value?.correctAttempts)
}))
</script>

<template>
  <section class="learning-stats">
    <div class="panel-head">
      <div>
        <h2>累计学习概览</h2>
        <p>优先看回刷压力和掌握结构，再决定下一轮该先复盘哪一科。</p>
      </div>
      <span class="head-badge">错题本视角</span>
    </div>

    <div v-if="loading" class="panel-placeholder">
      正在汇总你的累计做题数据...
    </div>

    <div v-else-if="overview" class="panel-body">
      <div class="spotlight-grid">
        <article class="spotlight-card review-card tone-review">
          <span class="label">错题回刷池</span>
          <strong><AnimatedNumber :value="wrongCollectedTotal" /></strong>
          <p>
            错题本里已有 <AnimatedNumber :value="wrongCollectedTotal" /> 道重点回刷题；
            另有 <AnimatedNumber :value="unstableQuestionCount" /> 道题目前处于“模糊 / 待攻克”。
          </p>
          <div class="card-meta">
            <span class="meta-chip">累计作答覆盖 {{ formatPercent(overview.coverageRate) }}%</span>
            <span v-if="reviewPressureSubject" class="meta-chip accent">优先回刷 {{ reviewPressureSubject.label }}</span>
          </div>
        </article>

        <article class="spotlight-card status-card tone-status">
          <div class="status-head">
            <div>
              <span class="label">掌握状态分布</span>
              <strong><AnimatedNumber :value="taggedQuestionCount" /> / <AnimatedNumber :value="totalQuestions" /></strong>
              <p>{{ formatPercent(taggedRate) }}% 的题目已建立掌握标签</p>
            </div>
          </div>

          <div class="status-track" aria-hidden="true">
            <span
              v-for="item in statusDistribution"
              :key="item.key"
              class="status-segment"
              :class="item.tone"
              :style="{ width: `${item.percent}%` }"
              :title="`${item.label} ${item.count} 题`"
            ></span>
          </div>

          <div class="status-legend">
            <div v-for="item in statusDistribution" :key="item.key" class="legend-row">
              <span class="legend-dot" :class="item.tone"></span>
              <span class="legend-label">{{ item.label }}</span>
              <strong><AnimatedNumber :value="item.count" /></strong>
              <small>{{ formatPercent(item.percent) }}%</small>
            </div>
          </div>
        </article>

        <article class="spotlight-card stability-card tone-stability">
          <span class="label">客观题稳定度</span>
          <template v-if="stabilitySummary.objectiveAttemptCount > 0">
            <strong>{{ formatPercent(stabilitySummary.attemptAccuracy) }}%</strong>
            <p>
              按全部客观题尝试统计；最近一次作答正确率为
              {{ formatPercent(stabilitySummary.objectiveAccuracy) }}%。
            </p>
            <div class="card-meta">
              <span class="meta-chip">累计尝试 {{ stabilitySummary.objectiveAttemptCount }} 次</span>
              <span class="meta-chip">{{ stabilitySummary.correctAttempts }} 次答对</span>
            </div>
          </template>
          <p v-else>先完成几道客观题，我们再帮你判断回刷后是否更稳定。</p>
        </article>
      </div>

      <div class="focus-grid">
        <article class="focus-card">
          <span class="focus-label">回刷压力最大</span>
          <template v-if="reviewPressureSubject">
            <strong>{{ reviewPressureSubject.label }}</strong>
            <p>
              错题本 {{ reviewPressureSubject.wrongCollected }} 题，
              模糊/待攻克 {{ reviewPressureSubject.fuzzyCount + reviewPressureSubject.unknownCount }} 题。
            </p>
          </template>
          <p v-else>当前没有明显积压的回刷学科。</p>
        </article>

        <article class="focus-card">
          <span class="focus-label">待补标签</span>
          <template v-if="tagGapSubject">
            <strong>{{ tagGapSubject.label }}</strong>
            <p>
              还有 {{ tagGapSubject.unmarkedCount }} 道题未建立掌握标签；
              当前作答覆盖 {{ formatPercent(tagGapSubject.coverageRate) }}%。
            </p>
          </template>
          <p v-else>四科都已经建立了完整的掌握标签分布。</p>
        </article>

        <article class="focus-card">
          <span class="focus-label">当前最稳</span>
          <template v-if="strongestSubject">
            <strong>{{ strongestSubject.label }}</strong>
            <p>
              客观题正确率 {{ formatPercent(strongestSubject.objectiveAccuracy) }}%，
              基于 {{ strongestSubject.objectiveSubmittedQuestions }} 道已作答客观题。
            </p>
          </template>
          <p v-else>暂时还没有可比较的客观题样本。</p>
        </article>
      </div>
    </div>

    <div v-else class="panel-placeholder">
      暂无可展示的累计统计，先做几道题我们再来汇总。
    </div>
  </section>
</template>

<style scoped>
.learning-stats {
  margin-top: 1rem;
  padding: 1rem;
  border-radius: 18px;
  border: 1px solid #d8e4ef;
  background:
    radial-gradient(circle at top right, rgba(14, 165, 233, 0.12), transparent 30%),
    linear-gradient(135deg, #ffffff 0%, #f8fbff 100%);
  box-shadow: 0 16px 34px rgba(15, 23, 42, 0.08);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.panel-head h2 {
  margin: 0;
  font-size: 1.12rem;
  color: #0f172a;
}

.panel-head p {
  margin: 0.3rem 0 0;
  font-size: 0.85rem;
  color: #64748b;
}

.head-badge {
  display: inline-flex;
  align-items: center;
  padding: 0.25rem 0.62rem;
  border-radius: 999px;
  background: #dbeafe;
  color: #1d4ed8;
  font-size: 0.76rem;
  font-weight: 600;
}

.panel-placeholder {
  margin-top: 0.9rem;
  padding: 0.9rem 1rem;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.82);
  color: #64748b;
  font-size: 0.9rem;
}

.panel-body {
  margin-top: 0.9rem;
}

.spotlight-grid {
  display: grid;
  grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.25fr);
  grid-template-areas:
    'review status'
    'stability status';
  gap: 0.75rem;
}

.review-card {
  grid-area: review;
}

.status-card {
  grid-area: status;
}

.stability-card {
  grid-area: stability;
}

.spotlight-card,
.focus-card {
  min-width: 0;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.9);
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.16);
}

.spotlight-card {
  padding: 0.92rem 0.95rem;
}

.spotlight-card .label,
.focus-label {
  display: block;
  font-size: 0.8rem;
  color: #475569;
}

.spotlight-card strong {
  display: block;
  margin-top: 0.28rem;
  font-size: 1.45rem;
  color: #0f172a;
}

.spotlight-card p,
.focus-card p {
  margin: 0.4rem 0 0;
  font-size: 0.82rem;
  color: #64748b;
  line-height: 1.55;
}

.tone-review {
  background: linear-gradient(135deg, rgba(255, 237, 213, 0.92), rgba(255, 247, 237, 0.98));
}

.tone-status {
  background: linear-gradient(135deg, rgba(239, 246, 255, 0.94), rgba(255, 255, 255, 0.98));
}

.tone-stability {
  background: linear-gradient(135deg, rgba(220, 252, 231, 0.86), rgba(240, 253, 244, 0.98));
}

.card-meta {
  margin-top: 0.68rem;
  display: flex;
  flex-wrap: wrap;
  gap: 0.42rem;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.2rem 0.56rem;
  background: rgba(255, 255, 255, 0.74);
  color: #475569;
  font-size: 0.74rem;
  font-weight: 600;
}

.meta-chip.accent {
  background: rgba(37, 99, 235, 0.12);
  color: #1d4ed8;
}

.status-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.status-track {
  margin-top: 0.75rem;
  width: 100%;
  height: 14px;
  display: flex;
  overflow: hidden;
  border-radius: 999px;
  background: #e5edf7;
}

.status-segment {
  height: 100%;
  min-width: 0;
  transition: width 0.25s ease;
}

.status-legend {
  margin-top: 0.8rem;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.55rem;
}

.legend-row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 0.38rem;
  padding: 0.42rem 0.48rem;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.72);
}

.legend-dot {
  width: 0.68rem;
  height: 0.68rem;
  border-radius: 999px;
  flex-shrink: 0;
}

.legend-label {
  min-width: 0;
  color: #334155;
  font-size: 0.78rem;
  font-weight: 600;
}

.legend-row strong {
  margin: 0;
  font-size: 0.86rem;
  color: #0f172a;
}

.legend-row small {
  color: #64748b;
  font-size: 0.74rem;
}

.tone-mastered {
  background: #22c55e;
}

.tone-fuzzy {
  background: #f97316;
}

.tone-unknown {
  background: #ef4444;
}

.tone-unmarked {
  background: #cbd5e1;
}

.focus-grid {
  margin-top: 0.8rem;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.65rem;
}

.focus-card {
  padding: 0.82rem 0.9rem;
}

.focus-card strong {
  display: block;
  margin-top: 0.24rem;
  font-size: 1.04rem;
  color: #0f172a;
}

@media (max-width: 900px) {
  .spotlight-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-template-areas:
      'review stability'
      'status status';
  }

  .focus-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .panel-head {
    flex-direction: column;
  }

  .spotlight-grid,
  .focus-grid,
  .status-legend {
    grid-template-columns: minmax(0, 1fr);
  }

  .spotlight-grid {
    grid-template-areas:
      'review'
      'status'
      'stability';
  }
}
</style>
