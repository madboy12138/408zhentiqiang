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
  filterMode: {
    type: String,
    default: 'highlight'
  },
  stuck: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['change-filter', 'toggle-filter-mode'])

const items = [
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

const modeDescription = computed(() => {
  return props.filterMode === 'filter' ? '纯筛选：仅显示匹配题目。' : '高亮模式：不隐藏题目，仅弱化不匹配项。'
})

function changeFilter(key) {
  emit('change-filter', key)
}

function setFilterMode(mode) {
  emit('toggle-filter-mode', mode)
}
</script>

<template>
  <section class="sticky-stats" :class="{ stuck }">
    <div class="stats-head">
      <h2>{{ year }} 年 · 408</h2>
      <div class="head-tools">
        <span>完成 <AnimatedNumber :value="stats.finished" />/<AnimatedNumber :value="stats.total" />（<AnimatedNumber :value="progress" />%）</span>
        <div class="mode-switch" role="group" aria-label="筛选模式">
          <button
            type="button"
            :class="{ active: filterMode === 'highlight' }"
            :aria-pressed="filterMode === 'highlight'"
            @click="setFilterMode('highlight')"
          >
            高亮模式
          </button>
          <button
            type="button"
            :class="{ active: filterMode === 'filter' }"
            :aria-pressed="filterMode === 'filter'"
            @click="setFilterMode('filter')"
          >
            纯筛选
          </button>
        </div>
      </div>
    </div>

    <p class="mode-desc">{{ modeDescription }}</p>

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

    <p v-if="activeFilter !== 'all'" class="filter-tip">已筛选：再次点击当前状态可清除筛选。</p>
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

.head-tools {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
}

.mode-switch {
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  padding: 0.16rem;
  background: #ffffff;
  display: inline-flex;
  align-items: center;
  gap: 0.16rem;
}

.mode-switch button {
  border: none;
  background: transparent;
  color: #475569;
  border-radius: 999px;
  font-size: 0.75rem;
  padding: 0.22rem 0.56rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.mode-switch button:hover {
  color: #1e293b;
  background: #f1f5f9;
}

.mode-switch button.active {
  background: #e8f0ff;
  color: #1d4ed8;
  box-shadow: inset 0 0 0 1px rgba(59, 130, 246, 0.24);
}

.mode-desc {
  margin: 0.45rem 0 0;
  font-size: 0.78rem;
  color: #64748b;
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
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.5rem;
}

.filter-tip {
  margin: 0.5rem 0 0;
  font-size: 0.76rem;
  color: #64748b;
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
}
</style>
