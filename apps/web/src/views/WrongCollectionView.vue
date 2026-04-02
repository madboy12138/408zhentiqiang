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
  activeQuestionYear: {
    type: Number,
    default: null
  },
  selectedQuestionUid: {
    type: String,
    default: ''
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
  emit('toggle-wrong', question)
}

function wrongLevel(count) {
  const times = Number(count) || 0
  if (times >= 3) return 'high'
  if (times >= 2) return 'mid'
  return 'low'
}
</script>

<template>
  <section class="wrong-mode-head learn-glass-panel learn-hero-panel">
    <div class="head-left">
      <span class="head-eyebrow learn-eyebrow">错题复盘</span>
      <h2>按学科回看薄弱题，完成二次纠偏</h2>
      <p class="head-summary">把错题按学科集中整理，结合最近一次作答状态安排你的复盘顺序。</p>
      <p class="head-count">当前共有 <strong>{{ totalWrongCount }}</strong> 道待复盘错题</p>
    </div>
  </section>

  <section class="wrong-group-wrap">
    <article v-for="group in groups" :key="group.key" class="wrong-group-card learn-glass-panel">
      <header class="wrong-group-head">
        <h3>{{ group.name }}</h3>
        <span>{{ group.count }} 题</span>
      </header>

      <div v-if="group.questions.length > 0" class="wrong-grid">
        <article
          v-for="question in group.questions"
          :key="question.questionUid"
          class="wrong-cell"
          :class="{ chosen: activeQuestionYear === question.year && selectedQuestionUid === question.questionUid }"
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
            <button class="wrong-view-btn learn-btn learn-btn-primary" @click="handleSelect(question)">开始复盘</button>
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
        <p>这一科暂时没有待复盘题，继续保持。</p>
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
  padding: 1rem 1.08rem;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.14), transparent 28%),
    radial-gradient(circle at 86% 18%, rgba(165, 180, 252, 0.14), transparent 26%),
    linear-gradient(135deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 58%, rgba(238, 242, 255, 0.88) 100%);
}

.head-left {
  display: grid;
  gap: 0.14rem;
}

.head-eyebrow {
  letter-spacing: 0.04em;
}

.head-left h2 {
  margin: 0;
  font-size: clamp(1.32rem, 2.2vw, 1.8rem);
  line-height: 1.14;
  color: var(--learn-text-strong);
  font-weight: 800;
  letter-spacing: -0.04em;
}

.head-summary {
  margin: 0;
  color: var(--learn-text-body);
  line-height: 1.62;
  font-size: 0.93rem;
}

.head-count {
  margin: 0;
  font-size: 0.86rem;
  color: var(--learn-text-muted);
  line-height: 1.7;
}

.head-count strong {
  color: var(--learn-text-strong);
  font-size: 1.04rem;
}

.clear-btn {
  border: none;
  background: #fef2f2;
  color: #dc2626;
  border-radius: 999px;
  padding: 0.38rem 0.68rem;
  font-size: 0.82rem;
  cursor: pointer;
}

.wrong-group-wrap {
  display: grid;
  gap: 1rem;
}

.wrong-group-card {
  border-radius: 16px;
  padding: 1rem 1.04rem;
}

.wrong-group-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.7rem;
}

.wrong-group-head h3 {
  margin: 0;
  font-size: 1rem;
  color: var(--learn-text-strong);
  font-weight: 700;
}

.wrong-group-head span {
  font-size: 0.86rem;
  color: var(--learn-text-body);
  font-weight: 700;
}

.wrong-grid {
  display: grid;
  gap: 0;
  background: transparent;
}

.wrong-cell {
  position: relative;
  width: 100%;
  min-height: 4.2rem;
  border: 1px solid transparent;
  border-bottom: 1px solid rgba(255, 255, 255, 0.74);
  border-radius: 0;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.78) 0%, rgba(248, 250, 252, 0.7) 100%);
  color: var(--learn-text-body);
  display: flex;
  align-items: center;
  gap: 0.7rem;
  padding: 0.9rem 0.2rem;
  transition: background-color 0.22s ease, box-shadow 0.22s ease, transform 0.22s ease, border-color 0.22s ease;
}

.wrong-cell:first-child {
  border-top-left-radius: 12px;
  border-top-right-radius: 12px;
}

.wrong-cell:last-child {
  border-bottom: none;
  border-bottom-left-radius: 12px;
  border-bottom-right-radius: 12px;
}

.wrong-cell:hover {
  transform: translateY(-1px);
  border-color: rgba(191, 219, 254, 0.76);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.9) 0%, rgba(241, 245, 249, 0.82) 100%);
  box-shadow: 0 14px 24px rgba(15, 23, 42, 0.055);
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
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.92) 0%, rgba(241, 245, 249, 0.84) 100%);
  color: var(--learn-text-muted);
  font-size: 0.78rem;
  font-weight: 700;
  white-space: nowrap;
  border: 1px solid rgba(255, 255, 255, 0.74);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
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
  border-color: rgba(191, 219, 254, 0.92);
  background:
    radial-gradient(circle at top left, rgba(219, 234, 254, 0.82), transparent 40%),
    linear-gradient(180deg, rgba(239, 246, 255, 0.96) 0%, rgba(244, 247, 255, 0.96) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 16px 26px rgba(37, 99, 235, 0.1);
}

.wrong-title {
  color: var(--learn-text-strong);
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
  gap: 0.32rem;
}

.meta-main-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.45rem;
}

.wrong-meta {
  display: inline-flex;
  align-items: center;
  gap: 0.26rem;
  color: var(--learn-text-muted);
  font-size: 0.72rem;
  line-height: 1.25;
}

.wrong-meta.strong {
  border-radius: 999px;
  padding: 0.18rem 0.46rem;
  background: #fef2f2;
  color: #ef4444;
  font-weight: 600;
}

.wrong-meta.strong.level-low {
  background: #fef2f2;
  color: #ef4444;
}

.wrong-meta.strong.level-mid {
  background: #fff1f2;
  color: #dc2626;
}

.wrong-meta.strong.level-high {
  background: #fee2e2;
  color: #dc2626;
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
  padding: 0.16rem 0.46rem;
  line-height: 1.1;
  white-space: nowrap;
  border: none;
}

.status-chip.status-unanswered {
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.96) 0%, rgba(241, 245, 249, 0.9) 100%);
  color: var(--learn-text-muted);
}

.status-chip.status-answered {
  background: #eff6ff;
  color: #1d4ed8;
}

.status-chip.status-correct {
  background: #ecfdf5;
  color: #16a34a;
}

.status-chip.status-wrong {
  background: linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(254, 226, 226, 0.9) 100%);
  color: var(--learn-danger-text);
}

.wrong-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 0.44rem;
}

.wrong-view-btn {
  font-size: 0.76rem;
  padding: 0.46rem 0.8rem;
}

.wrong-cell .star-btn {
  width: 1.32rem;
  height: 1.32rem;
  border: 1px solid var(--learn-line-muted);
  border-radius: 999px;
  background: var(--learn-ghost-soft);
  color: var(--learn-text-soft);
  font-size: 0.7rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.18s ease, background-color 0.18s ease, color 0.18s ease, box-shadow 0.18s ease;
  box-shadow: var(--learn-panel-shadow-soft);
}

.wrong-cell .star-btn:hover {
  transform: scale(1.14);
  background: #fee2e2;
  color: #ef4444;
}

.wrong-empty {
  min-height: 148px;
  border-radius: 16px;
  border: 1px dashed rgba(148, 163, 184, 0.32);
  background: rgba(248, 250, 252, 0.88);
  display: grid;
  place-items: center;
  gap: 0.62rem;
  text-align: center;
  padding: 2.25rem 0;
}

.wrong-empty p {
  margin: 0;
  font-size: 0.875rem;
  color: var(--learn-text-muted);
  line-height: 1.75;
}

.empty-illustration {
  width: 3.5rem;
  height: 3.5rem;
  border-radius: 999px;
  background: #f8fafc;
  color: #94a3b8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.empty-illustration svg {
  width: 1.7rem;
  height: 1.7rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 2.1;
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
