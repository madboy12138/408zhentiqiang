<script setup>
/**
 * WrongCollectionView
 * 错题本视图，按学科分组展示错题并提供复习操作。
 */
import { computed } from 'vue'
import { getQuestionStatusLabel, normalizeQuestionStatus } from '../utils/questionStatus'

const props = defineProps({
  groups: {
    type: Array,
    required: true
  },
  selectedYear: {
    type: Number,
    default: null
  },
  selectedQuestionId: {
    type: Number,
    default: null
  }
})

const emit = defineEmits(['select', 'toggle-wrong'])

const totalWrongCount = computed(() => {
  return (props.groups || []).reduce((sum, group) => sum + (Number(group.count) || 0), 0)
})

function handleSelect(question) {
  emit('select', question)
}

function handleToggleWrong(question) {
  emit('toggle-wrong', { year: question.year, id: question.id })
}

function wrongLevel(count) {
  const times = Number(count) || 0
  if (times >= 3) return 'high'
  if (times >= 2) return 'mid'
  return 'low'
}
</script>

<template>
  <section class="wrong-mode-head">
    <div class="head-left">
      <p class="head-count">当前共有 <strong>{{ totalWrongCount }}</strong> 道待复盘错题</p>
    </div>
  </section>

  <section class="wrong-group-wrap">
    <article v-for="group in groups" :key="group.key" class="wrong-group-card">
      <header class="wrong-group-head">
        <h3>{{ group.name }}</h3>
        <span>{{ group.count }} 题</span>
      </header>

      <div v-if="group.questions.length > 0" class="wrong-grid">
        <article
          v-for="question in group.questions"
          :key="`${question.year}-${question.id}`"
          class="wrong-cell"
          :class="{ chosen: selectedYear === question.year && selectedQuestionId === question.id }"
        >
          <div class="wrong-left">
            <span class="wrong-badge">{{ question.year }} · 第 {{ question.id }} 题</span>
          </div>

          <button class="wrong-center" @click="handleSelect(question)">
            <span class="wrong-title">{{ question.title }}</span>
          </button>

          <div class="wrong-right">
            <div class="meta-main-row">
              <span class="wrong-meta strong" :class="`level-${wrongLevel(question.wrongCount)}`">
                <span class="meta-icon" aria-hidden="true">
                  <svg viewBox="0 0 16 16">
                    <path d="M8 2.3l5.3 9.2H2.7L8 2.3z" />
                    <path d="M8 6v2.5" />
                    <circle cx="8" cy="10.8" r="0.55" />
                  </svg>
                </span>
                错误 {{ question.wrongCount }} 次
              </span>
              <span class="status-chip" :class="`status-${normalizeQuestionStatus(question.status)}`">
                {{ getQuestionStatusLabel(question.status) }}
              </span>
            </div>
            <span class="wrong-meta subtle">
              <span class="meta-icon" aria-hidden="true">
                <svg viewBox="0 0 16 16">
                  <circle cx="8" cy="8" r="5.8" />
                  <path d="M8 4.8v3.4l2.2 1.3" />
                </svg>
              </span>
              作答时间 {{ question.wrongLastTriggeredText }}
            </span>
          </div>

          <div class="wrong-actions">
            <button class="wrong-view-btn" @click="handleSelect(question)">去练习</button>
            <button
              class="star-btn active"
              title="取消收录"
              @click.stop="handleToggleWrong(question)"
            >★</button>
          </div>
        </article>
      </div>

      <div v-else class="wrong-empty">
        <div class="empty-illustration" aria-hidden="true">
          <svg viewBox="0 0 64 64">
            <circle cx="32" cy="32" r="24" />
            <path d="M22 34l7 7 13-15" />
          </svg>
        </div>
        <p>太棒了，该学科暂时没有错题</p>
      </div>
    </article>
  </section>
</template>

<style scoped>
.wrong-mode-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.8rem;
  padding: 0.36rem 0.1rem;
}

.head-left {
  display: grid;
  gap: 0.08rem;
}

.head-count {
  margin: 0;
}

.head-count {
  font-size: 0.86rem;
  color: #334155;
}

.head-count strong {
  color: #0f172a;
}

.clear-btn {
  border: 1px solid #fca5a5;
  background: #fff1f2;
  color: #be123c;
  border-radius: 8px;
  padding: 0.38rem 0.68rem;
  font-size: 0.82rem;
  cursor: pointer;
}

.wrong-group-wrap {
  display: grid;
  gap: 0.75rem;
}

.wrong-group-card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 0.8rem;
}

.wrong-group-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.55rem;
}

.wrong-group-head h3 {
  margin: 0;
  font-size: 0.94rem;
  color: #0f172a;
}

.wrong-group-head span {
  font-size: 0.8rem;
  color: #64748b;
}

.wrong-grid {
  display: grid;
  gap: 0.58rem;
}

.wrong-cell {
  position: relative;
  width: 100%;
  min-height: 4.2rem;
  border: 1px solid rgba(148, 163, 184, 0.45);
  border-radius: 10px;
  background: #fffbf6;
  color: #7c2d12;
  display: flex;
  align-items: center;
  gap: 0.7rem;
  padding: 0.58rem 0.64rem;
  transition: transform 0.22s ease, background-color 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
}

.wrong-cell:hover {
  background: #ffffff;
  transform: translateY(-2px);
  border-color: #fdba74;
  box-shadow: 0 14px 24px rgba(249, 115, 22, 0.16);
}

.wrong-left {
  width: 9.8rem;
  flex-shrink: 0;
}

.wrong-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  border-radius: 999px;
  padding: 0.34rem 0.62rem;
  background: #ffedd5;
  color: #9a3412;
  font-size: 0.78rem;
  font-weight: 700;
  white-space: nowrap;
}

.wrong-center {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  text-align: left;
  padding: 0;
  cursor: pointer;
}

.wrong-cell.chosen {
  border-color: #f97316;
  box-shadow: 0 0 0 2px rgba(249, 115, 22, 0.2);
}

.wrong-title {
  color: #7c2d12;
  font-size: 0.84rem;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
}

.wrong-right {
  width: 10rem;
  flex-shrink: 0;
  display: grid;
  gap: 0.2rem;
}

.meta-main-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.35rem;
}

.wrong-meta {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  color: #64748b;
  font-size: 0.72rem;
  line-height: 1.25;
}

.wrong-meta.strong {
  color: #7c2d12;
  font-weight: 600;
}

.wrong-meta.strong.level-low {
  color: #c2410c;
}

.wrong-meta.strong.level-mid {
  color: #9a3412;
}

.wrong-meta.strong.level-high {
  color: #b91c1c;
}

.wrong-meta.subtle {
  color: #94a3b8;
}

.meta-icon {
  width: 0.78rem;
  height: 0.78rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #94a3b8;
  flex-shrink: 0;
}

.wrong-meta.strong .meta-icon {
  color: #ea580c;
}

.wrong-meta.strong.level-mid .meta-icon {
  color: #ea580c;
}

.wrong-meta.strong.level-high .meta-icon {
  color: #dc2626;
}

.meta-icon svg {
  width: 0.74rem;
  height: 0.74rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.status-chip {
  font-size: 0.68rem;
  border-radius: 999px;
  padding: 0.12rem 0.42rem;
  border: 1px solid transparent;
  line-height: 1.1;
  white-space: nowrap;
}

.status-chip.status-unseen {
  background: #eef2f7;
  color: #64748b;
  border-color: #d5dde9;
}

.status-chip.status-learned {
  background: var(--status-learned-bg);
  color: var(--status-learned-text);
  border-color: #86efac;
}

.status-chip.status-fuzzy {
  background: var(--status-fuzzy-bg);
  color: var(--status-fuzzy-text);
  border-color: #fdba74;
}

.status-chip.status-wrong {
  background: var(--status-wrong-bg);
  color: var(--status-wrong-text);
  border-color: #fca5a5;
}

.wrong-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 0.36rem;
}

.wrong-view-btn {
  border: 1px solid #ea580c;
  border-radius: 8px;
  background: #ea580c;
  color: #fff;
  font-weight: 600;
  font-size: 0.76rem;
  padding: 0.34rem 0.66rem;
  cursor: pointer;
  transition: all 0.2s ease;
}

.wrong-view-btn:hover {
  border-color: #c2410c;
  background: #c2410c;
  box-shadow: 0 8px 14px rgba(194, 65, 12, 0.24);
}

.wrong-cell .star-btn {
  width: 1.32rem;
  height: 1.32rem;
  border: 1px solid #fdba74;
  border-radius: 999px;
  background: #fff;
  color: #d97706;
  font-size: 0.7rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.wrong-cell .star-btn:hover {
  transform: scale(1.14);
  box-shadow: 0 6px 12px rgba(245, 158, 11, 0.28);
}

.wrong-empty {
  min-height: 120px;
  border: 1px dashed #dbe3ee;
  border-radius: 10px;
  background: #f8fafc;
  display: grid;
  place-items: center;
  gap: 0.32rem;
  text-align: center;
  padding: 0.65rem;
}

.wrong-empty p {
  margin: 0;
  font-size: 0.83rem;
  color: #64748b;
}

.empty-illustration {
  width: 2.5rem;
  height: 2.5rem;
  color: rgba(148, 163, 184, 0.45);
}

.empty-illustration svg {
  width: 100%;
  height: 100%;
  fill: none;
  stroke: currentColor;
  stroke-width: 2.3;
  stroke-linecap: round;
  stroke-linejoin: round;
}

@media (max-width: 900px) {
  .wrong-mode-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .wrong-cell {
    flex-wrap: wrap;
    align-items: flex-start;
    gap: 0.5rem 0.65rem;
  }

  .wrong-left,
  .wrong-right {
    width: 100%;
  }

  .wrong-actions {
    margin-left: 0;
    width: 100%;
    justify-content: flex-end;
  }
}
</style>
