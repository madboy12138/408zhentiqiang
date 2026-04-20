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
const shouldShowCollectionAction = computed(() => props.questions.length > 1)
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
  <section class="wrong-book-page campaign-shell">
    <header class="global-overview-panel learn-glass-panel" aria-label="错题概览">
      <div class="overview-copy-head">
        <span class="learn-eyebrow">错题中心</span>
        <h2>按学科开始复盘错题</h2>
      </div>
      <div class="overview-summary-stats">
        <strong>{{ totalWrongCount }}</strong>
        <span>待复盘错题</span>
      </div>
    </header>

    <div class="campaign-main">
      <aside class="campaign-sidebar">
        <section class="sidebar-nav-shell learn-glass-panel" aria-label="错题学科切换">
          <div class="sidebar-nav-scroll learn-soft-scroll">
            <div class="sidebar-nav">
              <button
                v-for="tab in tabs"
                :key="tab.key"
                type="button"
                class="sidebar-nav-item"
                :class="{ active: activeSubject === tab.key }"
                @click="emit('change-subject', tab.key)"
              >
                <div class="sidebar-nav-main">
                  <div class="sidebar-nav-heading">
                    <span class="sidebar-nav-label">{{ tab.label }}</span>
                    <span class="sidebar-nav-count">{{ tab.count }} 题</span>
                  </div>
                </div>
              </button>
            </div>
          </div>
        </section>
      </aside>

      <div class="campaign-content">
        <section class="wrong-book-list-panel learn-glass-panel">
          <div class="wrong-book-list-toolbar">
            <div>
              <h3>{{ activeSubjectLabel }}</h3>
              <p>{{ hasQuestions ? `${questions.length} 题待复盘` : '当前分类暂无错题' }}</p>
            </div>
            <button
              v-if="shouldShowCollectionAction"
              type="button"
              class="primary-btn"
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
                <strong class="wrong-book-item-title">
                  {{ question.title }}
                </strong>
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
                <button type="button" class="secondary-btn" @click="emit('open-question', question)">
                  复盘本题
                </button>
                <button
                  type="button"
                  class="wrong-book-remove-btn"
                  title="移出错题中心"
                  aria-label="移出错题中心"
                  @click="emit('remove-question', question)"
                >
                  <span class="wrong-book-remove-btn-icon" aria-hidden="true">×</span>
                  <span class="wrong-book-remove-btn-text">移出错题中心</span>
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
            <strong>这一类暂无错题</strong>
          </div>
        </section>
      </div>
    </div>
  </section>
</template>

<style scoped>
.campaign-shell {
  display: grid;
  gap: 24px;
}

.campaign-main {
  display: grid;
  gap: 24px;
  grid-template-columns: 240px 1fr;
  align-items: start;
}

.campaign-sidebar {
  position: sticky;
  top: 24px;
}

.campaign-content {
  display: grid;
  gap: 24px;
  min-width: 0;
}

/* Global Overview Panel */
.global-overview-panel {
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: 1rem;
  padding: 24px 32px;
  border-radius: 20px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.05);
}

.overview-copy-head {
  display: grid;
  gap: 0.26rem;
  max-width: 42rem;
}

.overview-copy-head h2 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: clamp(1.3rem, 2vw, 1.76rem);
  line-height: 1.12;
  letter-spacing: -0.04em;
}

.overview-summary-stats {
  flex-shrink: 0;
  min-width: 10.5rem;
  padding: 0.2rem 0 0.2rem 1.25rem;
  border-left: 1px solid rgba(148, 163, 184, 0.24);
  display: grid;
  align-content: center;
  justify-items: end;
}

.overview-summary-stats strong {
  color: var(--card-accent-strong, #1d4ed8);
  font-size: clamp(1.8rem, 3vw, 2.3rem);
  line-height: 1;
}

.overview-summary-stats span {
  margin-top: 0.3rem;
  color: var(--learn-text-muted);
  font-size: 0.82rem;
  font-weight: 700;
}

/* Sidebar Nav */
.sidebar-nav-shell {
  padding: 12px;
  overflow: hidden;
  border-radius: 16px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
}

.sidebar-nav-scroll {
  overflow-y: auto;
  overflow-x: hidden;
  max-height: calc(100vh - 180px);
  padding-right: 8px; /* For scrollbar */
}

.sidebar-nav-scroll::-webkit-scrollbar {
  width: 6px;
}
.sidebar-nav-scroll::-webkit-scrollbar-thumb {
  background: rgba(148, 163, 184, 0.4);
  border-radius: 4px;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: 100%;
}

.sidebar-nav-item {
  min-width: 176px;
  display: grid;
  gap: 12px;
  align-content: start;
  padding: 16px 20px;
  text-align: left;
  border: 1px solid transparent;
  border-radius: 12px;
  background: transparent;
  cursor: pointer;
  transition: transform 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
}

.sidebar-nav-item:hover {
  transform: translateY(-2px);
  background: rgba(248, 250, 252, 0.6);
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
}

.sidebar-nav-item.active {
  border-color: rgba(59, 130, 246, 0.3);
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.9), rgba(239, 246, 255, 0.7));
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.15);
}

.sidebar-nav-main {
  display: grid;
  gap: 10px;
  min-width: 0;
}

.sidebar-nav-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.sidebar-nav-label {
  color: var(--text-main, #0f172a);
  font-size: 1.05rem;
  line-height: 1;
  font-weight: 800;
}

.sidebar-nav-count {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.04);
  color: var(--text-muted, #64748b);
  font-size: 0.75rem;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
}

.sidebar-nav-item.active .sidebar-nav-count {
  background: rgba(59, 130, 246, 0.1);
  color: var(--card-accent-strong, #3b82f6);
}

/* List Panel */
.wrong-book-list-panel {
  padding: 24px;
  border-radius: 20px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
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

/* Buttons */
.primary-btn {
  border-radius: 8px;
  font-size: 0.82rem;
  font-weight: 700;
  border: 1px solid transparent;
  background: linear-gradient(135deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  color: #ffffff;
  cursor: pointer;
  padding: 0.6rem 1.1rem;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.2),
    0 10px 24px color-mix(in srgb, var(--card-accent, #3b82f6) 18%, rgba(15, 23, 42, 0.04));
  transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
}

.primary-btn:hover {
  transform: translateY(-1px);
  filter: brightness(1.03);
}

.primary-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.secondary-btn {
  border: 1px solid var(--learn-line-muted);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--learn-text-strong);
  cursor: pointer;
  font-size: 0.82rem;
  font-weight: 600;
  padding: 0.6rem 1.1rem;
  box-shadow: var(--learn-panel-shadow-xs);
  transition: background-color 0.18s ease;
}

.secondary-btn:hover {
  background: rgba(255, 255, 255, 0.98);
}

/* List Items */
.wrong-book-list {
  display: grid;
  gap: 0;
}

.wrong-book-item {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) auto auto;
  gap: 0.72rem;
  align-items: center;
  padding: 1.25rem 1.15rem;
  background: transparent;
  border-radius: 16px;
  margin-bottom: 0.5rem;
  transition: transform 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease;
}

.wrong-book-item:hover {
  background: rgba(255, 255, 255, 0.88);
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.04);
  transform: translateY(-2px);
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
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 0.92rem;
  font-weight: 800;
  line-height: 1.34;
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
  min-height: 18rem;
  display: grid;
  place-items: center;
  gap: 0.5rem;
  text-align: center;
  border-radius: 20px;
  border: 1px dashed rgba(148, 163, 184, 0.28);
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.6) 0%, rgba(255, 255, 255, 0.8) 100%);
  padding: 2.5rem 1rem;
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
  .campaign-main {
    grid-template-columns: 1fr;
  }
  .campaign-sidebar {
    position: static;
  }

  .sidebar-nav-scroll {
    overflow-x: auto;
    overflow-y: hidden;
    max-height: none;
    padding-bottom: 8px;
    padding-right: 0;
  }
  .sidebar-nav-scroll::-webkit-scrollbar {
    height: 6px;
    width: auto;
  }
  .sidebar-nav {
    flex-direction: row;
    min-width: 100%;
  }

  .global-overview-panel,
  .wrong-book-list-toolbar,
  .wrong-book-item {
    grid-template-columns: 1fr;
  }
  
  .global-overview-panel {
    flex-direction: column;
    align-items: flex-start;
  }

  .overview-summary-stats {
    width: 100%;
    justify-items: start;
    padding: 0.8rem 0 0;
    border-left: 0;
    border-top: 1px solid rgba(148, 163, 184, 0.22);
  }

  .wrong-book-list-toolbar {
    flex-direction: column;
    align-items: stretch;
  }
  
  .wrong-book-list-toolbar .primary-btn {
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
