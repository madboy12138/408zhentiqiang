<script setup>
import { useExamReviewPage } from '../composables/pages/useExamReviewPage'
import {
  reviewResultLabel,
  reviewResultTone,
  reviewSecondaryLine
} from '../utils/examReviewPresentation'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  },
  scope: {
    type: String,
    default: 'reviewable'
  },
  backLabel: {
    type: String,
    default: '返回考试结果'
  }
})

const emit = defineEmits(['back', 'wrong-book-updated'])

const {
  actionErrorText,
  isSavingWrongBook,
  isInWrongBook,
  wrongBookButtonLabel,
  addSingleToWrongBook,
  loading,
  errorText,
  summary,
  reviewItems,
  selectedItem,
  selectedItemReviewModel,
  reviewScopeLabel,
  selectedItemTypeLabel,
  selectedItemReviewComponent,
  selectedItemReviewComponentProps,
  renderMarkdown,
  loadReviewWorkspace,
  handleSelectItem,
  handleBack,
  footerBackText
} = useExamReviewPage(props, emit)
</script>

<template>
  <section class="exam-review-view">
    <div class="review-toolbar">
      <div class="review-toolbar-main">
        <div class="review-toolbar-row">
          <button type="button" class="page-back-btn" @click="handleBack">
            <svg class="back-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path d="M11.5 5.5L7 10l4.5 4.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            <span>返回</span>
          </button>
          <h2>考试复盘</h2>
        </div>
        <div class="review-toolbar-facts">
          <span>{{ reviewScopeLabel }}</span>
          <span>当前题量 {{ summary.totalReviewItems }}</span>
        </div>
      </div>
    </div>

    <div v-if="loading && !reviewItems.length && !selectedItem" class="review-state">正在加载本场考试复盘内容...</div>
    <div v-else-if="errorText" class="review-state error">
      <strong>考试复盘加载失败</strong>
      <p>{{ errorText }}</p>
      <button type="button" class="retry-btn" @click="loadReviewWorkspace">重新获取</button>
    </div>

    <template v-else>
      <div v-if="actionErrorText" class="action-state error">{{ actionErrorText }}</div>

      <div v-if="reviewItems.length" class="review-layout">
        <aside class="review-list">
          <button
            v-for="item in reviewItems"
            :key="item.questionUid"
            type="button"
            class="review-list-item"
            :class="{
              active: selectedItem?.questionUid === item.questionUid
            }"
            @click="handleSelectItem(item.questionUid)"
          >
            <div class="review-item-top">
              <div class="review-item-title-line">
                <span class="result-dot" :class="reviewResultTone(item)"></span>
                <strong>{{ item.year }} 年第 {{ item.questionId }} 题</strong>
              </div>
              <span class="review-item-status" :class="reviewResultTone(item)">{{ reviewResultLabel(item) }}</span>
            </div>
            <p class="review-item-subline">{{ reviewSecondaryLine(item) }}</p>
          </button>
        </aside>

        <section v-if="selectedItem" class="review-workspace">
          <header class="workspace-head">
            <div class="workspace-head-main">
              <span class="question-order">第 {{ selectedItem.questionId }} 题</span>
              <h3>{{ selectedItem.title || '错题复盘区' }}</h3>
              <div class="workspace-meta">
                <span class="meta-chip">{{ selectedItem.subjectLabel || selectedItem.subject }}</span>
                <span class="meta-chip outline">{{ selectedItemTypeLabel }}</span>
                <span class="meta-chip answer">
                  {{ selectedItemReviewModel.answerSummaryLabel }}：{{ selectedItemReviewModel.answerSummaryValue }}
                </span>
                <span
                  v-for="chip in selectedItemReviewModel.headerChips || []"
                  :key="chip.key"
                  class="meta-chip"
                  :class="chip.tone || 'outline'"
                >
                  {{ chip.text }}
                </span>
              </div>
            </div>
          </header>

          <div class="workspace-static">
            <article class="review-block stem-block">
              <h4>题干</h4>
              <div class="markdown-content" v-html="renderMarkdown(selectedItem.stem)"></div>
            </article>

            <component :is="selectedItemReviewComponent" v-bind="selectedItemReviewComponentProps" />
          </div>

          <div class="analysis-scroll">
            <article class="review-block analysis-block">
              <h4>解析</h4>
              <div class="markdown-content" v-html="renderMarkdown(selectedItem.analysis || '这道题暂时还没有补充解析。')"></div>
            </article>
          </div>

          <footer class="workspace-actions">
            <button
              type="button"
              class="primary-btn"
              :class="{ 'is-added': isInWrongBook(selectedItem.questionUid) }"
              :disabled="isSavingWrongBook(selectedItem.questionUid)"
              :title="isInWrongBook(selectedItem.questionUid) ? '再次点击可移出错题本' : '加入错题本'"
              @click="addSingleToWrongBook(selectedItem)"
            >
              {{ wrongBookButtonLabel(selectedItem) }}
            </button>
          </footer>
        </section>
      </div>

      <div v-else class="review-empty">
        <strong>这场考试暂时没有需要复盘的题目</strong>
        <p>这次状态不错，可以直接返回结果页查看成绩，或者继续下一场模拟。</p>
      </div>

      <div class="review-exit-actions">
        <button type="button" class="review-exit-btn" @click="handleBack">{{ footerBackText() }}</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.exam-review-view {
  --glass-border: rgba(255, 255, 255, 0.82);
  --glass-bg: linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.88) 100%);
  display: flex;
  flex-direction: column;
  gap: 0.95rem;
  min-height: 0;
  height: calc(100dvh - 7.5rem);
  overflow: hidden;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.08), transparent 20%),
    linear-gradient(180deg, #f8fafc 0%, #f1f5f9 42%, #f8fafc 100%);
}

.review-toolbar,
.review-list,
.review-workspace,
.review-state,
.review-empty {
  border: 1px solid var(--glass-border);
  border-radius: 24px;
  background: var(--glass-bg);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 18px 38px rgba(15, 23, 42, 0.055);
  backdrop-filter: blur(18px);
}

.review-toolbar {
  padding: 0.84rem 1.02rem 0.88rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  flex-shrink: 0;
  background:
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.22), transparent 28%),
    linear-gradient(135deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 100%);
}

.review-toolbar-main {
  display: grid;
  gap: 0.48rem;
  min-width: 0;
}

.review-toolbar-row {
  display: flex;
  align-items: center;
  gap: 0.62rem;
  flex-wrap: wrap;
}

.page-back-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.76);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.78) 0%, rgba(248, 250, 252, 0.74) 100%);
  color: #64748b;
  cursor: pointer;
  min-height: 2.125rem;
  padding: 0.44rem 0.78rem;
  font-size: 0.875rem;
  font-weight: 700;
  line-height: 1;
  transition:
    background-color 0.2s ease,
    color 0.2s ease,
    opacity 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.2s ease;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 10px 18px rgba(148, 163, 184, 0.08);
}

.page-back-btn:hover {
  transform: translateY(-1px);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.84) 0%, rgba(239, 246, 255, 0.76) 100%);
  color: #0f172a;
}

.back-icon {
  width: 0.95rem;
  height: 0.95rem;
  flex-shrink: 0;
}

.review-toolbar-row h2 {
  margin: 0;
  color: #0f172a;
  font-size: 1.22rem;
  line-height: 1.2;
}

.review-toolbar-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.review-toolbar-facts span {
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.76);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.82) 0%, rgba(241, 245, 249, 0.78) 100%);
  padding: 0.26rem 0.56rem;
  color: #475569;
  font-size: 0.74rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.78);
}

.retry-btn,
.primary-btn {
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 800;
  border: 1px solid #2563eb;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 56%, #1d4ed8 100%);
  color: #ffffff;
  cursor: pointer;
  padding: 0.56rem 0.9rem;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 14px 24px rgba(37, 99, 235, 0.2);
}

.primary-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.primary-btn.is-added {
  border-color: #bbf7d0;
  background: linear-gradient(180deg, #f0fdf4 0%, #dcfce7 100%);
  color: #15803d;
  box-shadow: none;
}

.primary-btn.is-added:not(:disabled):hover {
  border-color: #86efac;
  background: #dcfce7;
}

.review-state,
.review-empty {
  padding: 1rem 1.1rem;
  color: #334155;
}

.review-state.error {
  border-color: rgba(254, 202, 202, 0.92);
  background:
    radial-gradient(circle at top right, rgba(254, 202, 202, 0.24), transparent 28%),
    linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(255, 255, 255, 0.92) 100%);
}

.review-state p,
.review-empty p {
  margin: 0.3rem 0 0;
  line-height: 1.65;
  color: #475569;
}

.review-exit-actions {
  margin-top: auto;
  padding-top: 0.35rem;
  display: flex;
  justify-content: center;
  flex-shrink: 0;
}

.review-exit-btn {
  border: 1px solid #2563eb;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 56%, #1d4ed8 100%);
  color: #ffffff;
  border-radius: 999px;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 14px 26px rgba(37, 99, 235, 0.2);
  min-height: 2.8rem;
  padding: 0.84rem 1.7rem;
  font-size: 0.95rem;
  font-weight: 700;
  line-height: 1;
  letter-spacing: 0.01em;
  cursor: pointer;
  transition: background-color 0.2s ease, transform 0.18s ease, box-shadow 0.18s ease;
}

.review-exit-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 14px 24px rgba(37, 99, 235, 0.2);
}

.retry-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #334155;
  cursor: pointer;
  padding: 0.5rem 0.84rem;
}

.action-state {
  border-radius: 16px;
  padding: 0.72rem 0.86rem;
  font-size: 0.84rem;
  font-weight: 700;
  flex-shrink: 0;
}

.action-state.error {
  border: 1px solid #fecaca;
  background: linear-gradient(180deg, #fff1f2 0%, #fff7f7 100%);
  color: #b91c1c;
}

.action-state.success {
  border: 1px solid #bbf7d0;
  background: linear-gradient(180deg, #f0fdf4 0%, #ecfdf5 100%);
  color: #15803d;
}

.review-layout {
  display: grid;
  grid-template-columns: minmax(280px, 336px) minmax(0, 1.45fr);
  gap: 1.08rem;
  min-width: 0;
  min-height: 500px;
  flex: 1 1 0;
  align-items: stretch;
  overflow: hidden;
}

.review-list {
  padding: 0.5rem;
  display: flex;
  flex-direction: column;
  gap: 4px;
  align-content: start;
  align-self: stretch;
  height: 100%;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  background:
    radial-gradient(circle at top left, rgba(191, 219, 254, 0.16), transparent 28%),
    linear-gradient(180deg, rgba(248, 250, 252, 0.86) 0%, rgba(241, 245, 249, 0.78) 100%);
}

.review-list-item {
  --review-item-pad-y: 20px;
  --review-item-pad-x: 22px;
  --review-item-top-height: 18px;
  position: relative;
  border: 1px solid transparent !important;
  outline: none !important;
  box-shadow: none !important;
  border-radius: 18px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.76) 0%, rgba(248, 250, 252, 0.72) 100%);
  padding: var(--review-item-pad-y) var(--review-item-pad-x);
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-height: 0;
  transition: background-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 8px 18px rgba(148, 163, 184, 0.06);
}

.review-list-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: calc(var(--review-item-pad-y) + (var(--review-item-top-height) / 2));
  transform: translateY(-50%);
  height: 16px;
  width: 3px;
  border-radius: 0 4px 4px 0;
  background: transparent;
  transition: background 0.2s;
}

.review-list-item:hover {
  transform: translateY(-1px);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.86) 0%, rgba(241, 245, 249, 0.8) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.8),
    0 14px 26px rgba(15, 23, 42, 0.06);
}

.review-list-item.active {
  background:
    radial-gradient(circle at top left, rgba(219, 234, 254, 0.82), transparent 44%),
    linear-gradient(180deg, rgba(239, 246, 255, 0.96) 0%, rgba(244, 247, 255, 0.96) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 16px 28px rgba(37, 99, 235, 0.12);
}

.review-list-item.active::before {
  background: #3b82f6;
}

.review-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 15px;
  width: 100%;
  min-height: var(--review-item-top-height);
}

.review-item-title-line {
  display: inline-flex;
  align-items: center;
  gap: 15px;
  min-width: 0;
  flex: 1;
}

.result-dot {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 999px;
  flex: 0 0 auto;
  background: #cbd5e1;
}

.result-dot.correct {
  background: #16a34a;
}

.result-dot.wrong {
  background: #dc2626;
}

.result-dot.unanswered {
  background: #94a3b8;
}

.result-dot.subjective,
.result-dot.subjective-graded {
  background: #0284c7;
}

.result-dot.subjective-pending {
  background: #f59e0b;
}

.result-dot.subjective-failed {
  background: #dc2626;
}

.review-item-title-line strong {
  color: #374151;
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.review-list-item.active .review-item-title-line strong {
  color: #1d4ed8;
}

.review-item-status {
  flex: 0 0 auto;
  color: #9ca3af;
  font-size: 0.75rem;
  font-weight: 500;
  line-height: 1;
}

.review-item-status.correct {
  color: #059669;
}

.review-item-status.wrong {
  color: #dc2626;
}

.review-item-status.unanswered {
  color: #94a3b8;
}

.review-item-status.subjective,
.review-item-status.subjective-graded {
  color: #0369a1;
}

.review-item-status.subjective-pending {
  color: #b45309;
}

.review-item-status.subjective-failed {
  color: #b91c1c;
}

.review-item-subline {
  margin: 0;
  color: #6b7280;
  font-size: 0.75rem;
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.review-list-item.active .review-item-subline {
  color: #4b5563;
}

.review-workspace {
  display: flex;
  flex-direction: column;
  align-self: stretch;
  position: relative;
  height: 100%;
  min-width: 0;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  background:
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.14), transparent 26%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 100%);
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.45) transparent;
}

.workspace-head {
  padding: 0.95rem 1.1rem 0.82rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.78);
  display: block;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  z-index: 20;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  backdrop-filter: blur(18px);
}

.workspace-head-main {
  display: grid;
  gap: 0.52rem;
  min-width: 0;
}

.question-order {
  display: inline-flex;
  align-items: center;
  padding: 0.28rem 0.58rem;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.76);
  background: linear-gradient(90deg, rgba(219, 234, 254, 0.96) 0%, rgba(224, 231, 255, 0.92) 100%);
  color: #1d4ed8;
  font-size: 0.76rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.76);
}

.workspace-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 1.06rem;
  line-height: 1.45;
}

.workspace-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.34rem 0.62rem;
  border: 1px solid rgba(255, 255, 255, 0.74);
  background: linear-gradient(180deg, rgba(239, 246, 255, 0.92) 0%, rgba(224, 231, 255, 0.88) 100%);
  color: #1d4ed8;
  font-size: 0.74rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.74);
}

.meta-chip.answer {
  background: linear-gradient(180deg, #fff7ed 0%, #ffedd5 100%);
  color: #b45309;
}

.meta-chip.correct {
  background: linear-gradient(180deg, #ecfdf5 0%, #dcfce7 100%);
  color: #047857;
}

.meta-chip.outline {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.9) 100%);
  border: 1px solid rgba(226, 232, 240, 0.88);
  color: #475569;
}

.workspace-static {
  display: grid;
  gap: 0.68rem;
  padding: 0.82rem 1.02rem 0.68rem;
  border-bottom: 1px solid #edf2f7;
  align-content: start;
  flex: 0 0 auto;
  max-height: none;
  overflow: visible;
}

.analysis-scroll {
  flex: 1 0 auto;
  padding: 0.82rem 1.02rem 0.68rem;
  overflow: visible;
}

.review-workspace::-webkit-scrollbar,
.review-list::-webkit-scrollbar {
  width: 7px;
  height: 7px;
}

.review-workspace::-webkit-scrollbar-track,
.review-list::-webkit-scrollbar-track {
  background: transparent;
}

.review-workspace::-webkit-scrollbar-thumb,
.review-list::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.4);
}

.review-block {
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 20px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(248, 250, 252, 0.88) 100%);
  padding: 0.84rem 0.92rem;
  height: auto;
  min-height: 0;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 10px 22px rgba(148, 163, 184, 0.05);
}

.review-block h4 {
  margin: 0 0 0.58rem;
  color: #0f172a;
  font-size: 0.96rem;
}

.stem-block {
  max-height: none;
  overflow: visible;
}

.options-block {
  padding: 0.74rem 0.82rem;
  overflow: visible;
}

.review-option-list {
  display: grid;
  gap: 0.48rem;
}

.review-option-list.compact {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.42rem;
}

.review-option {
  border: 1px solid rgba(226, 232, 240, 0.88);
  border-radius: 18px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  padding: 0.68rem 0.9rem;
  display: flex;
  align-items: flex-start;
  gap: 0.72rem;
  transition: border-color 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease;
}

.review-option-main {
  min-width: 0;
  flex: 1 1 auto;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0.62rem;
  align-items: flex-start;
}

.review-option.option-default:hover {
  border-color: #93c5fd;
  box-shadow: 0 8px 18px rgba(37, 99, 235, 0.08);
}

.review-option.option-correct {
  border-color: #86efac;
  background: linear-gradient(180deg, #f0fdf4 0%, #ecfdf5 100%);
}

.review-option.option-wrong {
  border-color: #fca5a5;
  background: linear-gradient(180deg, #fef2f2 0%, #fff1f2 100%);
}

.option-state-icon {
  margin-left: auto;
  font-size: 1rem;
  font-weight: 900;
  line-height: 1;
  flex: 0 0 auto;
  align-self: center;
}

.option-state-icon.state-correct {
  color: #16a34a;
}

.option-state-icon.state-wrong {
  color: #dc2626;
}

.sub-question-list {
  display: grid;
  gap: 0.55rem;
}

.sub-question-item {
  border: 1px solid rgba(226, 232, 240, 0.88);
  border-radius: 14px;
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.92) 0%, rgba(255, 255, 255, 0.88) 100%);
  padding: 0.72rem 0.78rem;
}

.sub-question-item strong {
  color: #0f172a;
  font-size: 0.88rem;
}

.sub-question-item p,
.subjective-answer-text,
.subjective-empty-tip {
  margin: 0.35rem 0 0;
  color: #475569;
  line-height: 1.72;
  white-space: pre-wrap;
  word-break: break-word;
}

.subjective-empty-tip {
  color: #64748b;
}

.option-key {
  width: 1.68rem;
  height: 1.68rem;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  display: inline-grid;
  place-items: center;
  font-weight: 800;
  font-size: 0.78rem;
  line-height: 1;
}

.review-option.option-correct .option-key {
  background: #dcfce7;
  color: #15803d;
}

.review-option.option-wrong .option-key {
  background: #fee2e2;
  color: #b91c1c;
}

.option-copy {
  min-width: 0;
}

.analysis-block {
  min-height: 100%;
}

.stem-block .markdown-content :deep(img) {
  max-height: min(180px, 22vh);
  width: auto;
  object-fit: contain;
}

.workspace-actions {
  border-top: 1px solid rgba(255, 255, 255, 0.78);
  padding: 0.8rem 1.1rem calc(0.86rem + env(safe-area-inset-bottom, 0px));
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.85rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 -10px 20px rgba(15, 23, 42, 0.05);
  flex-shrink: 0;
  margin-top: auto;
  position: sticky;
  bottom: 0;
  z-index: 20;
}

.markdown-content :deep(p) {
  margin: 0.28rem 0;
  color: #334155;
  font-size: 0.94rem;
  line-height: 1.82;
}

.review-option .markdown-content :deep(p) {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.58;
}

.review-option .markdown-content :deep(p + p) {
  margin-top: 0.16rem;
}

.markdown-content :deep(pre) {
  margin: 0.55rem 0;
  padding: 0.8rem 0.9rem;
  border-radius: 14px;
  border: 1px solid rgba(219, 234, 254, 0.82);
  background: linear-gradient(180deg, rgba(248, 251, 255, 0.92) 0%, rgba(255, 255, 255, 0.9) 100%);
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: 14px;
}

@media (max-width: 1100px) {
  .exam-review-view {
    height: auto;
    min-height: 0;
    overflow: visible;
  }

  .review-layout {
    grid-template-columns: 1fr;
    gap: 0.9rem;
    min-height: 0;
    height: auto;
    overflow: visible;
  }

  .review-list,
  .review-workspace {
    position: static;
    height: auto;
  }

  .review-list {
    display: flex;
    flex-wrap: nowrap;
    align-items: stretch;
    max-width: 100%;
    overflow-x: auto;
    overflow-y: hidden;
    padding: 0.35rem 0.1rem 0.55rem;
    gap: 0.4rem;
    scroll-snap-type: x proximity;
  }

  .review-list-item {
    flex: 0 0 224px;
    min-height: 88px;
    scroll-snap-align: start;
  }

  .review-option-list.compact {
    grid-template-columns: 1fr;
  }

  .review-workspace {
    height: auto;
    overflow: visible;
  }

  .workspace-static {
    min-height: 0;
    max-height: none;
    overflow: visible;
  }

  .analysis-scroll {
    flex: initial;
    max-height: none;
    overflow: visible;
  }

  .workspace-actions {
    margin-top: 0;
  }
}

@media (max-width: 720px) {
  .review-toolbar,
  .workspace-actions {
    flex-direction: column;
    align-items: flex-start;
  }

  .review-toolbar {
    padding: 0.82rem 0.96rem;
  }

  .review-toolbar-main {
    width: 100%;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.6rem;
  }

  .review-list-item {
    flex-basis: 210px;
    min-height: 86px;
  }

  .workspace-head,
  .workspace-actions {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .workspace-static,
  .analysis-scroll {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .workspace-meta {
    gap: 0.4rem;
  }

  .meta-chip {
    font-size: 0.72rem;
  }

  .workspace-actions {
    gap: 0.7rem;
  }

  .primary-btn {
    width: 100%;
    justify-content: center;
  }
}
</style>
