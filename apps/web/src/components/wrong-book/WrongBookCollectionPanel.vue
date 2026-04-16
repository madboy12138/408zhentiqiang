<script setup>
import { computed } from 'vue'
import { getWrongBookStatusMeta } from '../../utils/questionStatus'
import { reviewPointLine } from '../../utils/examReviewPresentation'

const props = defineProps({
  tabs: {
    type: Array,
    default: () => []
  },
  activeSubject: {
    type: String,
    default: 'all'
  },
  activeSubjectLabel: {
    type: String,
    default: '全部'
  },
  questions: {
    type: Array,
    default: () => []
  },
  totalWrongCount: {
    type: Number,
    default: 0
  }
})

const emit = defineEmits(['change-subject', 'start-review', 'open-question', 'remove-question'])

const hasQuestions = computed(() => props.questions.length > 0)
const primaryActionLabel = computed(() => {
  if (props.activeSubject === 'all') return '开始复盘全部错题'
  return `开始复盘${props.activeSubjectLabel}`
})
const subjectNameMap = computed(() => Object.fromEntries(props.tabs.map((subject) => [subject.key, subject.label])))

function wrongLevel(count) {
  const times = Number(count) || 0
  if (times >= 3) return 'focus'
  if (times >= 2) return 'watch'
  return 'trace'
}

function subjectLine(question) {
  const explicitLabel = String(question?.subjectLabel || '').trim()
  if (explicitLabel) return explicitLabel

  const subjectKey = String(question?.subject || '').trim()
  return subjectNameMap.value[subjectKey] || '未分类'
}

function knowledgeLine(question) {
  const pointLabel = reviewPointLine(question)
  return pointLabel && pointLabel !== '未标注知识点'
    ? `${subjectLine(question)} · ${pointLabel}`
    : subjectLine(question)
}
</script>

<template>
  <section class="wrong-book-page">
    <header class="wrong-book-summary learn-glass-panel learn-hero-panel">
      <div class="wrong-book-summary-copy">
        <span class="learn-eyebrow">错题复盘</span>
        <h2>更快定位错题，按学科进入连续复盘</h2>
        <p>把长页面压缩成一个清晰工作区，先选学科，再进入专注复盘流程。</p>
      </div>
      <div class="wrong-book-summary-stats">
        <strong>{{ totalWrongCount }}</strong>
        <span>待复盘错题</span>
      </div>
    </header>

    <section class="wrong-book-tabs" aria-label="错题学科切换">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        class="wrong-book-tab"
        :class="{ active: activeSubject === tab.key }"
        @click="emit('change-subject', tab.key)"
      >
        <span>{{ tab.label }}</span>
        <span class="wrong-book-tab-count">{{ tab.count }}</span>
      </button>
    </section>

    <section class="wrong-book-list-panel learn-glass-panel">
      <div class="wrong-book-list-toolbar">
        <div>
          <h3>{{ activeSubjectLabel }}</h3>
          <p>{{ hasQuestions ? `当前列表共 ${questions.length} 道题，可直接进入连续复盘。` : '当前分类暂时没有待复盘错题。' }}</p>
        </div>
        <button
          type="button"
          class="wrong-book-primary-action learn-btn learn-btn-primary"
          :disabled="!hasQuestions"
          @click="emit('start-review')"
        >
          {{ primaryActionLabel }}
        </button>
      </div>

      <div v-if="hasQuestions" class="wrong-book-list">
        <article
          v-for="question in questions"
          :key="question.questionUid"
          class="wrong-book-item"
        >
          <div class="wrong-book-item-main">
            <span class="wrong-book-item-order">{{ question.year }} · 第 {{ question.id }} 题</span>
            <button type="button" class="wrong-book-item-title" @click="emit('open-question', question)">
              {{ question.title }}
            </button>
            <p class="wrong-book-item-knowledge">{{ knowledgeLine(question) }}</p>
          </div>

          <div class="wrong-book-item-meta">
            <span class="wrong-book-error-chip" :class="`level-${wrongLevel(question.wrongCount)}`">
              错误 {{ question.wrongCount }} 次
            </span>
            <span class="wrong-book-status-chip" :class="`tone-${getWrongBookStatusMeta(question.status).tone}`">
              {{ getWrongBookStatusMeta(question.status).label }}
            </span>
            <span class="wrong-book-time">作答时间 {{ question.wrongLastTriggeredText }}</span>
          </div>

          <div class="wrong-book-item-actions">
            <button type="button" class="learn-btn learn-btn-secondary" @click="emit('open-question', question)">
              复盘本题
            </button>
            <button
              type="button"
              class="wrong-book-remove-btn"
              title="移出错题本"
              aria-label="移出错题本"
              @click="emit('remove-question', question)"
            >
              <span class="wrong-book-remove-btn-icon" aria-hidden="true">×</span>
              <span class="wrong-book-remove-btn-text">移出错题本</span>
            </button>
          </div>
        </article>
      </div>

      <div v-else class="wrong-book-empty">
        <div class="wrong-book-empty-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24">
            <path d="M5 12.5 9.2 17 19 7.5" />
          </svg>
        </div>
        <strong>这一类暂时没有待复盘题</strong>
        <p>可以切换其他学科，或者继续做题积累新的复盘样本。</p>
      </div>
    </section>
  </section>
</template>

<style scoped>
.wrong-book-page {
  display: grid;
  gap: 1rem;
}

.wrong-book-summary {
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: 1rem;
  padding: 1.1rem 1.16rem;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.16), transparent 28%),
    radial-gradient(circle at 90% 12%, rgba(191, 219, 254, 0.2), transparent 24%),
    linear-gradient(135deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
}

.wrong-book-summary-copy {
  display: grid;
  gap: 0.26rem;
  max-width: 42rem;
}

.wrong-book-summary-copy h2 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: clamp(1.3rem, 2vw, 1.76rem);
  line-height: 1.12;
  letter-spacing: -0.04em;
}

.wrong-book-summary-copy p {
  margin: 0;
  color: var(--learn-text-body);
  line-height: 1.65;
  font-size: 0.92rem;
}

.wrong-book-summary-stats {
  flex-shrink: 0;
  min-width: 10.5rem;
  padding: 0.2rem 0 0.2rem 1.25rem;
  border-left: 1px solid rgba(148, 163, 184, 0.24);
  display: grid;
  align-content: center;
  justify-items: end;
}

.wrong-book-summary-stats strong {
  color: var(--learn-primary-strong);
  font-size: clamp(1.8rem, 3vw, 2.3rem);
  line-height: 1;
}

.wrong-book-summary-stats span {
  margin-top: 0.3rem;
  color: var(--learn-text-muted);
  font-size: 0.82rem;
  font-weight: 700;
}

.wrong-book-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.wrong-book-tab {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.84);
  color: var(--learn-text-body);
  padding: 0.56rem 0.92rem;
  font-size: 0.86rem;
  font-weight: 800;
  cursor: pointer;
  transition: transform 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease, color 0.18s ease;
  box-shadow: var(--learn-panel-shadow-soft);
}

.wrong-book-tab:hover {
  transform: translateY(-1px);
  background: rgba(239, 246, 255, 0.94);
  color: var(--learn-text-strong);
}

.wrong-book-tab.active {
  border-color: transparent;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 56%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 14px 24px rgba(37, 99, 235, 0.22);
}

.wrong-book-tab-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 1.5rem;
  padding: 0.18rem 0.36rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.18);
  font-size: 0.75rem;
  line-height: 1;
}

.wrong-book-list-panel {
  padding: 1rem 1.08rem;
}

.wrong-book-list-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  margin-bottom: 0.85rem;
}

.wrong-book-list-toolbar h3 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 1rem;
}

.wrong-book-list-toolbar p {
  margin: 0.2rem 0 0;
  color: var(--learn-text-muted);
  font-size: 0.84rem;
  line-height: 1.55;
}

.wrong-book-primary-action:disabled {
  opacity: 0.48;
  cursor: not-allowed;
}

.wrong-book-list {
  display: grid;
  gap: 0;
}

.wrong-book-item {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) auto auto;
  gap: 0.72rem;
  align-items: center;
  padding: 0.74rem 0.84rem;
  border-bottom: 1px solid rgba(226, 232, 240, 0.72);
}

.wrong-book-item:last-child {
  border-bottom: 0;
}

.wrong-book-item-main {
  min-width: 0;
  display: grid;
  gap: 0.18rem;
}

.wrong-book-item-order {
  display: inline-flex;
  align-items: center;
  justify-self: start;
  padding: 0;
  color: var(--learn-text-muted);
  font-size: 0.74rem;
  font-weight: 800;
}

.wrong-book-item-title {
  border: none;
  background: transparent;
  padding: 0;
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 0.92rem;
  font-weight: 800;
  line-height: 1.34;
  text-align: left;
  cursor: pointer;
}

.wrong-book-item-title:hover {
  color: var(--learn-primary-strong);
}

.wrong-book-item-knowledge {
  margin: 0;
  color: var(--learn-text-muted);
  font-size: 0.78rem;
  line-height: 1.35;
}

.wrong-book-item-meta {
  display: grid;
  justify-items: start;
  gap: 0.24rem;
  min-width: 8.8rem;
}

.wrong-book-error-chip,
.wrong-book-status-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.2rem 0.48rem;
  font-size: 0.72rem;
  font-weight: 800;
  line-height: 1.1;
}

.wrong-book-error-chip.level-trace {
  background: rgba(241, 245, 249, 0.96);
  color: #64748b;
}

.wrong-book-error-chip.level-watch {
  background: #fff7ed;
  color: #c2410c;
}

.wrong-book-error-chip.level-focus {
  background: #ffedd5;
  color: #9a3412;
}

.wrong-book-status-chip.tone-pending {
  background: #fff7ed;
  color: #c2410c;
}

.wrong-book-status-chip.tone-reviewed {
  background: #eff6ff;
  color: #1d4ed8;
}

.wrong-book-status-chip.tone-mastered {
  background: #ecfdf5;
  color: #15803d;
}

.wrong-book-time {
  color: #94a3b8;
  font-size: 0.72rem;
  line-height: 1.3;
}

.wrong-book-item-actions {
  display: inline-flex;
  align-items: center;
  gap: 0.44rem;
}

.wrong-book-remove-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.34rem;
  min-height: 2rem;
  padding: 0.34rem 0.68rem;
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--learn-text-soft);
  font-size: 0.8rem;
  font-weight: 800;
  cursor: pointer;
  transition: transform 0.18s ease, background-color 0.18s ease, color 0.18s ease;
}

.wrong-book-remove-btn:hover {
  transform: scale(1.06);
  background: #fee2e2;
  color: #ef4444;
}

.wrong-book-remove-btn-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1rem;
  height: 1rem;
  border-radius: 999px;
  background: currentColor;
  color: rgba(255, 255, 255, 0.92);
  font-size: 0.75rem;
  line-height: 1;
  flex-shrink: 0;
}

.wrong-book-remove-btn-text {
  white-space: nowrap;
}

.wrong-book-empty {
  min-height: 15rem;
  display: grid;
  place-items: center;
  gap: 0.5rem;
  text-align: center;
  border-radius: 20px;
  border: 1px dashed rgba(148, 163, 184, 0.3);
  background: rgba(248, 250, 252, 0.82);
  padding: 2rem 1rem;
}

.wrong-book-empty-icon {
  width: 3.4rem;
  height: 3.4rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.86);
  color: #94a3b8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.wrong-book-empty-icon svg {
  width: 1.5rem;
  height: 1.5rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.wrong-book-empty strong {
  color: var(--learn-text-strong);
  font-size: 0.96rem;
}

.wrong-book-empty p {
  margin: 0;
  color: var(--learn-text-muted);
  font-size: 0.84rem;
  line-height: 1.65;
  max-width: 26rem;
}

@media (max-width: 960px) {
  .wrong-book-summary,
  .wrong-book-list-toolbar,
  .wrong-book-item {
    grid-template-columns: 1fr;
  }

  .wrong-book-summary {
    align-items: flex-start;
  }

  .wrong-book-summary-stats {
    width: 100%;
    justify-items: start;
    padding: 0.8rem 0 0;
    border-left: 0;
    border-top: 1px solid rgba(148, 163, 184, 0.22);
  }

  .wrong-book-list-toolbar {
    justify-content: stretch;
  }

  .wrong-book-primary-action {
    width: 100%;
    justify-content: center;
  }

  .wrong-book-item-meta,
  .wrong-book-item-actions {
    width: 100%;
  }

  .wrong-book-item-actions {
    justify-content: flex-end;
  }
}
</style>
