<script setup>
/**
 * StickyStatsBar
 * 年份模式顶部吸顶统计栏，展示进度与状态筛选。
 */
import { computed } from 'vue'
import AnimatedNumber from './AnimatedNumber.vue'
import { normalizeQuestionStatus } from '../utils/questionStatus'

const props = defineProps({
  year: {
    type: [String, Number],
    required: true
  },
  questions: {
    type: Array,
    required: true
  },
  activeFilter: {
    type: String,
    default: 'all'
  },
  requestState: {
    type: String,
    default: 'idle'
  },
  errorText: {
    type: String,
    default: ''
  },
  stuck: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['change-filter', 'retry-load'])

const items = [
  { key: 'all', label: '全部', field: 'total', tone: 'tone-all' },
  { key: 'learned', label: '熟练', field: 'mastered', tone: 'tone-learned' },
  { key: 'fuzzy', label: '模糊', field: 'fuzzy', tone: 'tone-fuzzy' },
  { key: 'wrong', label: '不会', field: 'unknown', tone: 'tone-wrong' },
  { key: 'unseen', label: '未做', field: 'unmarked', tone: 'tone-unseen' }
]

const stats = computed(() => {
  const list = Array.isArray(props.questions) ? props.questions : []
  const total = list.length
  const finished = list.filter((question) => Boolean(question.isDone)).length
  const statuses = list.map((question) => normalizeQuestionStatus(question.status))
  const mastered = statuses.filter((status) => status === 'learned').length
  const fuzzy = statuses.filter((status) => status === 'fuzzy').length
  const unknown = statuses.filter((status) => status === 'wrong').length
  const unmarked = total - finished

  return { total, finished, mastered, fuzzy, unknown, unmarked }
})

const progress = computed(() => {
  const { finished, total } = stats.value
  return total === 0 ? 0 : Math.round((finished / total) * 100)
})

const activeFilterLabel = computed(() => {
  return items.find((item) => item.key === props.activeFilter)?.label || '全部'
})

const filterDescription = computed(() => {
  if (props.activeFilter === 'all') return '点击下方状态直接筛题。'
  return `当前只显示“${activeFilterLabel.value}”题目，点击“全部”或再次点击当前状态可恢复。`
})

const showInitialLoading = computed(() => props.requestState === 'loading' && props.questions.length === 0)
const showInitialError = computed(() => props.requestState === 'failed' && props.questions.length === 0)
const showRefreshLoading = computed(() => props.requestState === 'loading' && props.questions.length > 0)
const showRefreshError = computed(() => props.requestState === 'failed' && props.questions.length > 0)

function changeFilter(key) {
  emit('change-filter', key)
}

function retryLoad() {
  emit('retry-load')
}
</script>

<template>
  <section class="sticky-stats" :class="{ stuck }">
    <div class="stats-head">
      <h2>{{ year }} 年 · 408</h2>
      <div v-if="!showInitialLoading && !showInitialError" class="head-tools">
        <span>完成 <AnimatedNumber :value="stats.finished" />/<AnimatedNumber :value="stats.total" />（<AnimatedNumber :value="progress" />%）</span>
      </div>
      <span v-else class="head-state" :class="showInitialLoading ? 'loading' : 'error'">
        {{ showInitialLoading ? '载入中' : '加载失败' }}
      </span>
    </div>

    <template v-if="showInitialLoading">
      <p class="request-copy">正在同步这一年的题目清单和学习状态，题号矩阵马上就会填充出来。</p>
    </template>

    <template v-else-if="showInitialError">
      <div class="request-card error">
        <p>{{ errorText || '获取题库失败，请稍后重试。' }}</p>
        <button type="button" class="retry-link" @click="retryLoad">重新加载</button>
      </div>
    </template>

    <template v-else>
      <p class="filter-desc">{{ filterDescription }}</p>

      <div v-if="showRefreshLoading" class="request-inline info">
        正在同步最新题库，先展示上次加载到的内容。
      </div>
      <div v-else-if="showRefreshError" class="request-inline error">
        <span>{{ errorText || '题库刷新失败，先展示上次加载到的内容。' }}</span>
        <button type="button" class="retry-inline" @click="retryLoad">重试</button>
      </div>

      <div class="progress-track" aria-hidden="true">
        <div class="progress-fill" :style="{ transform: `scaleX(${progress / 100})` }"></div>
      </div>

      <div class="stats-items">
        <button
          v-for="item in items"
          :key="item.key"
          class="stat-pill"
          :class="[item.tone, { active: activeFilter === item.key }]"
          type="button"
          @click="changeFilter(item.key)"
        >
          <span class="label">{{ item.label }}</span>
          <strong><AnimatedNumber :value="stats[item.field]" /></strong>
        </button>
      </div>

      <p class="filter-tip">
        {{ activeFilter === 'all' ? '默认展示当前年份全部题目。' : '再次点击当前状态也可以清除筛选。' }}
      </p>
    </template>
  </section>
</template>

<style scoped>
.sticky-stats {
  position: sticky;
  top: 0.5rem;
  z-index: 12;
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 0.8rem;
  backdrop-filter: blur(6px);
  transition: box-shadow 0.22s ease, border-color 0.22s ease;
}

.sticky-stats.stuck {
  box-shadow: 0 10px 22px rgba(15, 23, 42, 0.12);
  border-color: #d6dfeb;
}

.stats-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
}

.stats-head h2 {
  margin: 0;
  font-size: 1.04rem;
  color: #0f172a;
}

.stats-head span {
  font-size: 0.88rem;
  color: #475569;
}

.head-state {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.3rem 0.7rem;
  font-size: 0.77rem;
  font-weight: 700;
}

.head-state.loading {
  background: #dbeafe;
  color: #1d4ed8;
}

.head-state.error {
  background: #fee2e2;
  color: #b91c1c;
}

.head-tools {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
}

.filter-desc {
  margin: 0.45rem 0 0;
  font-size: 0.78rem;
  color: #64748b;
}

.request-copy,
.request-inline,
.request-card {
  margin-top: 0.5rem;
  border-radius: 12px;
}

.request-copy {
  margin-bottom: 0;
  padding: 0.72rem 0.82rem;
  background: #f8fbff;
  color: #475569;
  font-size: 0.84rem;
  line-height: 1.6;
}

.request-card,
.request-inline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.7rem;
  padding: 0.62rem 0.78rem;
  font-size: 0.82rem;
}

.request-card.error,
.request-inline.error {
  border: 1px solid #fecaca;
  background: #fff7f7;
  color: #991b1b;
}

.request-inline.info {
  border: 1px solid #dbeafe;
  background: #f8fbff;
  color: #1e40af;
}

.request-card p {
  margin: 0;
  line-height: 1.55;
}

.progress-track {
  margin-top: 0.55rem;
  height: 7px;
  border-radius: 999px;
  background: #e8edf4;
  overflow: hidden;
}

.progress-fill {
  width: 100%;
  height: 100%;
  border-radius: 999px;
  transform-origin: left center;
  background: linear-gradient(90deg, #2563eb 0%, #38bdf8 100%);
  transition: transform 260ms ease;
}

.stats-items {
  margin-top: 0.65rem;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 0.5rem;
}

.filter-tip {
  margin: 0.5rem 0 0;
  font-size: 0.76rem;
  color: #64748b;
}

.retry-link,
.retry-inline {
  border: 1px solid rgba(148, 163, 184, 0.25);
  background: #ffffff;
  color: inherit;
  border-radius: 999px;
  cursor: pointer;
  font-size: 0.76rem;
  font-weight: 700;
  white-space: nowrap;
}

.retry-link {
  padding: 0.42rem 0.72rem;
}

.retry-inline {
  padding: 0.3rem 0.62rem;
}

.stat-pill {
  border: none;
  border-radius: 12px;
  background: #f8fafc;
  padding: 0.45rem 0.55rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.4rem;
  cursor: pointer;
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.12);
  transition: transform 0.2s ease, box-shadow 0.2s ease, filter 0.2s ease;
}

.stat-pill .label {
  font-size: 0.83rem;
  color: #475569;
}

.stat-pill strong {
  font-size: 0.95rem;
  color: #0f172a;
}

.stat-pill:hover {
  transform: translateY(-1px) scale(1.015);
  box-shadow: 0 10px 16px rgba(15, 23, 42, 0.1);
}

.stat-pill.tone-all {
  background: #eef4fb;
  box-shadow: inset 0 0 0 1px rgba(96, 165, 250, 0.18);
}

.stat-pill.tone-all .label,
.stat-pill.tone-all strong {
  color: #1e3a8a;
}

.stat-pill.tone-learned {
  background: var(--status-learned-bg);
  box-shadow: inset 0 0 0 1px rgba(134, 239, 172, 0.26);
}

.stat-pill.tone-learned .label,
.stat-pill.tone-learned strong {
  color: var(--status-learned-text);
}

.stat-pill.tone-fuzzy {
  background: var(--status-fuzzy-bg);
  box-shadow: inset 0 0 0 1px rgba(253, 186, 116, 0.3);
}

.stat-pill.tone-fuzzy .label,
.stat-pill.tone-fuzzy strong {
  color: var(--status-fuzzy-text);
}

.stat-pill.tone-wrong {
  background: var(--status-wrong-bg);
  box-shadow: inset 0 0 0 1px rgba(252, 165, 165, 0.32);
}

.stat-pill.tone-wrong .label,
.stat-pill.tone-wrong strong {
  color: var(--status-wrong-text);
}

.stat-pill.tone-unseen {
  background: #f8fafc;
  box-shadow: inset 0 0 0 1px rgba(148, 163, 184, 0.2);
}

.stat-pill.tone-unseen .label,
.stat-pill.tone-unseen strong {
  color: #334155;
}

.stat-pill.active {
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.22);
  filter: saturate(1.03);
}

.stat-pill.tone-all.active {
  background: #dbeafe;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.24);
}

.stat-pill.tone-learned.active {
  background: var(--status-learned-bg);
  box-shadow: 0 0 0 2px rgba(34, 197, 94, 0.24);
}

.stat-pill.tone-learned.active .label,
.stat-pill.tone-learned.active strong {
  color: var(--status-learned-text);
}

.stat-pill.tone-fuzzy.active {
  background: var(--status-fuzzy-bg);
  box-shadow: 0 0 0 2px rgba(249, 115, 22, 0.24);
}

.stat-pill.tone-fuzzy.active .label,
.stat-pill.tone-fuzzy.active strong {
  color: var(--status-fuzzy-text);
}

.stat-pill.tone-wrong.active {
  background: var(--status-wrong-bg);
  box-shadow: 0 0 0 2px rgba(220, 38, 38, 0.2);
}

.stat-pill.tone-wrong.active .label,
.stat-pill.tone-wrong.active strong {
  color: var(--status-wrong-text);
}

@media (max-width: 900px) {
  .stats-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .stats-items {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .request-card,
  .request-inline {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
