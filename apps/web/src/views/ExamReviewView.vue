<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import LearningBackButton from '../components/LearningBackButton.vue'
import ExamWorkspaceIllustration from '../components/workspace/ExamWorkspaceIllustration.vue'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'
import ReviewWorkspaceHeader from '../components/review/ReviewWorkspaceHeader.vue'
import ReviewWorkspaceShell from '../components/review/ReviewWorkspaceShell.vue'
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
const route = useRoute()
const { currentExamWorkspaceCard, currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)

const {
  actionErrorText,
  isSavingWrongBook,
  isInWrongBook,
  wrongBookButtonLabel,
  addSingleToWrongBook,
  objectiveWrongBookBatchButtonLabel,
  canAddObjectiveWrongBookBatch,
  isAddingObjectiveWrongBookBatch,
  addObjectiveWrongBookBatch,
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
  canRetrySelectedSubjectiveOcr,
  isRetryingSubjectiveOcr,
  retrySubjectiveOcrErrorText,
  retrySelectedSubjectiveOcr,
  renderMarkdown,
  loadReviewWorkspace,
  handleSelectItem,
  handleBack,
  shouldCollapseReviewRail,
  shouldShowBatchWrongBookAction
} = useExamReviewPage(props, emit)

const selectedItemHeaderChips = computed(() => {
  if (!selectedItem.value) return []
  return [
    {
      key: 'subject',
      text: selectedItem.value.subjectLabel || selectedItem.value.subject,
      className: 'meta-chip'
    },
    {
      key: 'type',
      text: selectedItemTypeLabel.value,
      tone: 'outline',
      className: 'meta-chip'
    },
    {
      key: 'answer-summary',
      text: `${selectedItemReviewModel.value.answerSummaryLabel}：${selectedItemReviewModel.value.answerSummaryValue}`,
      tone: 'answer',
      className: 'meta-chip'
    },
    ...((selectedItemReviewModel.value.headerChips || []).map((chip) => ({
      key: chip.key,
      text: chip.text,
      tone: chip.tone || 'outline',
      className: 'meta-chip'
    })))
  ]
})
</script>

<template>
  <section class="exam-review-view" :style="currentExamAccentStyle">
    <ReviewWorkspaceShell
      :loading="loading"
      :has-items="Boolean(reviewItems.length)"
      :has-workspace="Boolean(selectedItem)"
      :error-text="errorText"
      error-title="考试复盘加载失败"
      loading-text="复盘加载中..."
      :action-error-text="actionErrorText"
      toolbar-class="review-toolbar"
      layout-class="review-layout"
      list-class="review-list"
      workspace-class="review-workspace"
      empty-class="review-empty"
      :show-list="!shouldCollapseReviewRail"
      @retry="loadReviewWorkspace"
    >
      <template #toolbar>
        <div class="review-toolbar-main">
          <div class="review-toolbar-row">
            <LearningBackButton class="page-back-btn" :label="backLabel" @click="handleBack" />
            <span v-if="currentExamWorkspaceCard?.title" class="review-workspace-pill">{{ currentExamWorkspaceCard.title }}</span>
            <h2>考试复盘</h2>
          </div>
          <div class="review-toolbar-facts">
            <span>{{ reviewScopeLabel }}</span>
            <span>{{ `${summary.totalReviewItems} 题` }}</span>
          </div>
        </div>
        <div class="review-toolbar-side">
          <div v-if="currentExamWorkspaceCard?.iconKey" class="review-toolbar-art" aria-hidden="true">
            <span class="review-toolbar-art-halo"></span>
            <ExamWorkspaceIllustration
              :icon-key="currentExamWorkspaceCard.iconKey"
              :id-prefix="`review-toolbar-${route.query?.exam || 'default'}`"
              class="review-toolbar-illustration"
            />
          </div>
          <div v-if="reviewItems.length && shouldShowBatchWrongBookAction" class="review-toolbar-batch">
            <button
              type="button"
              class="batch-wrong-book-btn"
              :disabled="!canAddObjectiveWrongBookBatch"
              :aria-busy="isAddingObjectiveWrongBookBatch ? 'true' : 'false'"
              @click="addObjectiveWrongBookBatch"
            >
              {{ objectiveWrongBookBatchButtonLabel }}
            </button>
          </div>
        </div>
      </template>

      <template #list>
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
      </template>

      <template #workspace>
          <header class="workspace-head">
            <ReviewWorkspaceHeader
              :order-text="`第 ${selectedItem.questionId} 题`"
              order-class="question-order"
              :title="selectedItem.title || '题目详情'"
              meta-class="workspace-meta"
              :chips="selectedItemHeaderChips"
            />
          </header>

          <div class="workspace-flow">
            <article class="review-block stem-block">
              <h4>题干</h4>
              <div class="markdown-content" v-html="renderMarkdown(selectedItem.stem)"></div>
            </article>

            <component :is="selectedItemReviewComponent" v-bind="selectedItemReviewComponentProps" />

            <article class="review-block analysis-block">
              <h4>解析</h4>
              <div class="markdown-content" v-html="renderMarkdown(selectedItem.analysis || '暂无解析。')"></div>
            </article>
          </div>

          <footer class="workspace-actions">
            <p v-if="retrySubjectiveOcrErrorText" class="review-action-error">{{ retrySubjectiveOcrErrorText }}</p>
            <button
              v-if="canRetrySelectedSubjectiveOcr"
              type="button"
              class="secondary-btn"
              :disabled="isRetryingSubjectiveOcr"
              @click="retrySelectedSubjectiveOcr"
            >
              {{ isRetryingSubjectiveOcr ? '识别中...' : '重新识别' }}
            </button>
            <button
              type="button"
              class="primary-btn"
              :class="{ 'is-added': isInWrongBook(selectedItem.questionUid) }"
              :disabled="isSavingWrongBook(selectedItem.questionUid)"
              :title="isInWrongBook(selectedItem.questionUid) ? '再次点击可移出错题中心' : '加入错题中心'"
              @click="addSingleToWrongBook(selectedItem)"
            >
              {{ wrongBookButtonLabel(selectedItem) }}
            </button>
          </footer>
      </template>

      <template #empty>
        <strong>暂无可复盘题目</strong>
        <p>返回结果页，或继续下一场模考。</p>
      </template>
    </ReviewWorkspaceShell>
  </section>
</template>

<style scoped>
.exam-review-view {
  --review-shell-border: var(--learn-line-soft);
  --review-shell-surface-bg: var(--learn-panel-bg-white);
  --review-shell-toolbar-bg: rgba(255, 255, 255, 0.9);
  --review-shell-shadow: var(--learn-panel-shadow-soft);
  --review-shell-layout-columns: 280px minmax(0, 1fr);
  --review-shell-layout-min-height: 600px;
  --review-shell-layout-gap: 0.9rem;
  --review-shell-gap: 1rem;
  --review-shell-list-bg: rgba(255, 255, 255, 0.76);
  --review-shell-workspace-bg: transparent;
  --review-shell-radius: var(--learn-radius-lg);
  --review-shell-toolbar-padding: 1.1rem 1.25rem;
  --review-shell-list-padding: 0.5rem;
  --review-shell-list-gap: 0.35rem;
  --review-shell-state-padding: 1.25rem 1.35rem;
  --review-shell-error-bg: linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(255, 255, 255, 0.92) 100%);
  --review-shell-error-border: rgba(248, 113, 113, 0.36);
  --review-shell-footer-padding-top: 0;
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: calc(100dvh - 7.5rem);
  overflow: hidden;
  align-items: center;
  padding: 1.5rem 1.25rem 0;
  background: var(--learn-page-bg);
}

.exam-review-view :deep(.review-workspace-shell) {
  max-width: 1200px;
  width: 100%;
}

.exam-review-view :deep(.review-layout) {
  border-radius: var(--learn-radius-xl);
  overflow: hidden;
  border: 1px solid var(--review-shell-border);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.74) 0%, rgba(248, 250, 252, 0.64) 100%);
  box-shadow: var(--learn-panel-shadow);
  backdrop-filter: blur(20px);
  min-height: 0;
}

.exam-review-view :deep(.review-list) {
  padding-top: 0.5rem;
  padding-bottom: 0.5rem;
  border-right: 1px solid var(--learn-line-soft);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.72) 0%, rgba(248, 250, 252, 0.68) 100%);
  backdrop-filter: blur(16px);
}

.exam-review-view :deep(.review-workspace-shell-workspace.review-workspace) {
  min-height: 0;
  overflow: hidden;
}

.review-toolbar-main {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  flex: 1 1 auto;
  min-width: 0;
}

.review-toolbar-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.review-workspace-pill {
  display: inline-flex;
  align-items: center;
  min-height: 1.75rem;
  padding: 0.25rem 0.55rem;
  border-radius: 6px;
  border: 1px solid color-mix(in srgb, var(--card-accent, var(--learn-primary)) 18%, rgba(255, 255, 255, 0.82) 82%);
  background: color-mix(in srgb, var(--card-accent, var(--learn-primary)) 10%, rgba(255, 255, 255, 0.92) 90%);
  color: var(--card-accent-strong, var(--learn-primary-strong));
  font-size: 0.74rem;
  font-weight: 700;
}

.review-toolbar-row h2 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 1.22rem;
  line-height: 1.2;
}

.review-toolbar-side {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 1rem;
  flex: 0 1 auto;
}

.review-toolbar-art {
  width: 88px;
  height: 72px;
  display: grid;
  place-items: center;
}

.review-toolbar-art-halo {
  display: none;
}

.review-toolbar-illustration {
  width: 100%;
  max-width: 72px;
  filter: none;
}

.review-toolbar-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.review-toolbar-facts span {
  border-radius: 6px;
  border: 1px solid var(--learn-line-soft);
  background: rgba(255, 255, 255, 0.84);
  padding: 0.26rem 0.56rem;
  color: var(--learn-text-body);
  font-size: 0.74rem;
  font-weight: 600;
}

.review-toolbar-batch {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: center;
  gap: 0.5rem;
  min-width: min(100%, 18rem);
  padding: 0.75rem;
  border: 1px solid color-mix(in srgb, var(--card-accent, var(--learn-primary)) 18%, rgba(255, 255, 255, 0.82) 82%);
  border-radius: 8px;
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent, var(--learn-primary)) 12%, transparent 88%), transparent 46%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.86) 0%, rgba(239, 246, 255, 0.82) 100%);
  box-shadow: var(--learn-panel-shadow-xs);
}

.batch-wrong-book-btn {
  border-radius: 8px;
  border: 1px solid transparent;
  background: linear-gradient(135deg, var(--card-accent, var(--learn-primary)) 0%, var(--card-accent-strong, var(--learn-primary-strong)) 100%);
  color: #ffffff;
  cursor: pointer;
  min-height: 2.25rem;
  padding: 0.56rem 0.9rem;
  font-size: 0.8rem;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
  transition: background-color 0.18s ease;
}

.batch-wrong-book-btn:not(:disabled):hover {
  filter: brightness(1.03);
}

.batch-wrong-book-btn:disabled {
  background: #d1d5db;
  color: #9ca3af;
  cursor: not-allowed;
}

.review-toolbar-batch p {
  margin: 0;
  max-width: 23rem;
  color: var(--learn-text-muted);
  font-size: 0.74rem;
  font-weight: 500;
  line-height: 1.45;
}

.primary-btn {
  border-radius: 8px;
  font-size: 0.82rem;
  font-weight: 700;
  border: 1px solid transparent;
  background: linear-gradient(135deg, var(--card-accent, var(--learn-primary)) 0%, var(--card-accent-strong, var(--learn-primary-strong)) 100%);
  color: #ffffff;
  cursor: pointer;
  padding: 0.6rem 1rem;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.2),
    0 10px 24px color-mix(in srgb, var(--card-accent, var(--learn-primary)) 18%, rgba(15, 23, 42, 0.04));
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

.primary-btn.is-added {
  background: linear-gradient(135deg, #10b981 0%, #059669 100%);
  color: #ffffff;
}

.primary-btn.is-added:not(:disabled):hover {
  filter: brightness(1.03);
}

.secondary-btn {
  border: 1px solid var(--learn-line-muted);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--learn-text-strong);
  cursor: pointer;
  font-size: 0.82rem;
  font-weight: 600;
  padding: 0.56rem 0.9rem;
  box-shadow: var(--learn-panel-shadow-xs);
}

.secondary-btn:hover {
  background: rgba(255, 255, 255, 0.98);
}

.secondary-btn:disabled {
  cursor: wait;
  opacity: 0.64;
}

.review-action-error {
  margin: 0 auto 0 0;
  color: var(--learn-danger-text);
  font-size: 0.82rem;
  font-weight: 700;
}

.review-list-item {
  --review-item-pad-y: 1.1rem;
  --review-item-pad-x: 1.05rem;
  --review-item-top-height: 24px;
  position: relative;
  border: none !important;
  outline: none !important;
  box-shadow: none !important;
  border-radius: 8px;
  background: transparent;
  padding: var(--review-item-pad-y) var(--review-item-pad-x);
  margin: 6px 8px;
  text-align: left;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
  min-height: 84px;
  transition: transform 0.2s ease, background-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}

.review-list-item::before {
  content: '';
  position: absolute;
  left: 6px;
  top: 50%;
  transform: translateY(-50%);
  height: 26px;
  width: 3px;
  border-radius: 999px;
  background: transparent;
  transition: background 0.2s;
}

.review-list-item:hover {
  background: rgba(255, 255, 255, 0.78);
  box-shadow: var(--learn-panel-shadow-xs);
  transform: translateY(-1px);
}

.review-list-item.active {
  background:
    radial-gradient(circle at top left, color-mix(in srgb, var(--card-accent, var(--learn-primary)) 10%, transparent 90%), transparent 42%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(239, 246, 255, 0.9) 100%);
  box-shadow: var(--learn-panel-shadow-xs);
}

.review-list-item.active::before {
  background: linear-gradient(180deg, var(--card-accent, var(--learn-primary)) 0%, var(--card-accent-strong, var(--learn-primary-strong)) 100%);
}

.review-item-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.85rem;
  width: 100%;
  min-height: var(--review-item-top-height);
}

.review-item-title-line {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
  min-width: 0;
  flex: 1;
  padding-left: 0.1rem;
}

.result-dot {
  width: 6px;
  height: 6px;
  border-radius: 999px;
  flex: 0 0 auto;
  background: var(--learn-text-subtle);
}

.result-dot.correct {
  background: var(--status-correct-text, #15803d);
}

.result-dot.wrong {
  background: var(--status-wrong-text, #be123c);
}

.result-dot.unanswered {
  background: var(--learn-text-soft);
}

.result-dot.subjective,
.result-dot.subjective-graded {
  background: #7aa7eb;
}

.result-dot.subjective-partial,
.result-dot.subjective-pending {
  background: #ddb46f;
}

.result-dot.subjective-failed {
  background: #d99696;
}

.review-item-title-line strong {
  color: var(--learn-text-strong);
  font-size: 0.9rem;
  font-weight: 500;
  line-height: 1.45;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.review-list-item.active .review-item-title-line strong {
  color: var(--card-accent-strong, var(--learn-primary-strong));
  font-weight: 600;
}

.review-item-status {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 1.35rem;
  padding: 0.18rem 0.48rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.72);
  color: var(--learn-text-muted);
  font-size: 0.7rem;
  font-weight: 600;
  line-height: 1.1;
  white-space: nowrap;
}

.review-item-status.correct {
  background: var(--status-correct-bg, var(--learn-success-bg));
  color: var(--status-correct-text, var(--learn-success-text));
}

.review-item-status.wrong {
  background: var(--status-wrong-bg, var(--learn-danger-bg));
  color: var(--status-wrong-text, var(--learn-danger-text));
}

.review-item-status.unanswered {
  background: rgba(255, 255, 255, 0.72);
  color: var(--learn-text-soft);
}

.review-item-status.subjective,
.review-item-status.subjective-graded {
  background: color-mix(in srgb, var(--card-accent, var(--learn-primary)) 8%, rgba(255, 255, 255, 0.92) 92%);
  color: var(--card-accent-strong, var(--learn-primary-strong));
}

.review-item-status.subjective-partial,
.review-item-status.subjective-pending {
  background: var(--status-answered-bg, var(--learn-warning-bg));
  color: var(--status-answered-text, var(--learn-warning-text));
}

.review-item-status.subjective-failed {
  background: var(--status-wrong-bg, var(--learn-danger-bg));
  color: var(--status-wrong-text, var(--learn-danger-text));
}

.review-item-subline {
  margin: 0;
  color: var(--learn-text-muted);
  font-size: 0.75rem;
  line-height: 1.5;
  padding-left: 1rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.review-list-item.active .review-item-subline {
  color: var(--learn-text-body);
}

.workspace-head {
  padding: 1rem 1.25rem;
  border-bottom: 1px solid var(--learn-line-soft);
  display: block;
  flex-shrink: 0;
  position: relative;
  z-index: 1;
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(18px);
}

.workspace-flow {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  padding: 1.1rem 1.25rem 1.25rem;
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  scroll-behavior: smooth;
}

.review-block {
  border: 1px solid var(--learn-line-soft);
  border-radius: var(--learn-radius-lg);
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent, var(--learn-primary)) 8%, transparent 92%), transparent 38%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.9) 100%);
  padding: 1rem 1.1rem;
  height: auto;
  min-height: 0;
  isolation: isolate;
  position: relative;
  z-index: 0;
  box-shadow: var(--learn-panel-shadow-soft);
  backdrop-filter: blur(18px);
  flex: 0 0 auto;
}

.review-block h4 {
  position: relative;
  margin: 0 0 0.85rem;
  padding-left: 0.9rem;
  color: var(--learn-text-strong);
  font-size: 0.95rem;
}

.review-block h4::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0.12rem;
  width: 4px;
  height: calc(100% - 0.24rem);
  border-radius: 999px;
  background: linear-gradient(180deg, var(--card-accent, var(--learn-primary)) 0%, var(--card-accent-strong, var(--learn-primary-strong)) 100%);
  box-shadow: 0 6px 16px color-mix(in srgb, var(--card-accent, var(--learn-primary)) 24%, transparent 76%);
}

.stem-block {
  max-height: none;
}

.sub-question-list {
  display: grid;
  gap: 0.55rem;
}

.sub-question-item {
  border: 1px solid var(--learn-line-soft);
  border-radius: var(--learn-radius-sm);
  background: rgba(255, 255, 255, 0.84);
  padding: 0.72rem 0.78rem;
}

.sub-question-item strong {
  color: var(--learn-text-strong);
  font-size: 0.88rem;
}

.sub-question-item p,
.subjective-answer-text,
.subjective-empty-tip {
  margin: 0.35rem 0 0;
  color: var(--learn-text-body);
  line-height: 1.72;
  white-space: pre-wrap;
  word-break: break-word;
}

.subjective-empty-tip {
  color: var(--learn-text-muted);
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
  flex: 0 0 auto;
  min-height: 0;
}

.stem-block .markdown-content :deep(img) {
  max-height: min(180px, 22vh);
  width: auto;
  object-fit: contain;
}

.workspace-actions {
  border-top: 1px solid var(--learn-line-soft);
  padding: 0.95rem 1.25rem calc(0.95rem + env(safe-area-inset-bottom, 0px));
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.75rem;
  background: rgba(255, 255, 255, 0.84);
  box-shadow: 0 -10px 24px rgba(255, 255, 255, 0.72);
  flex-shrink: 0;
  position: relative;
  z-index: 1;
  backdrop-filter: blur(18px);
}

.markdown-content :deep(p) {
  margin: 0.28rem 0;
  color: var(--learn-text-body);
  font-size: 0.9rem;
  line-height: 1.75;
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
  border-radius: var(--learn-radius-sm);
  border: 1px solid color-mix(in srgb, var(--card-accent, var(--learn-primary)) 16%, rgba(255, 255, 255, 0.84) 84%);
  background: linear-gradient(180deg, rgba(248, 251, 255, 0.92) 0%, rgba(255, 255, 255, 0.9) 100%);
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: var(--learn-radius-sm);
}

@media (max-width: 1100px) {
  .exam-review-view {
    height: auto;
    min-height: 0;
    overflow: visible;
    padding: 0.75rem;
  }

  .review-toolbar-side {
    width: 100%;
    justify-content: flex-start;
    align-items: flex-start;
    flex-wrap: wrap;
  }

  .review-toolbar-art {
    width: 80px;
    height: 68px;
  }

  .review-list-item {
    flex: 0 0 220px;
    min-height: 100px;
    scroll-snap-align: start;
    margin: 6px 4px 6px 8px;
  }

  .review-toolbar-batch {
    justify-content: flex-start;
    flex-basis: 100%;
  }

  .review-option-list.compact {
    grid-template-columns: 1fr;
  }

  .workspace-flow {
    flex: initial;
    max-height: none;
    overflow: visible;
  }

  .workspace-actions {
    margin-top: 0;
  }
}

@media (max-width: 720px) {
  .review-toolbar-side {
    gap: 0.72rem;
  }

  .workspace-actions {
    flex-direction: column;
    align-items: flex-start;
  }

  .review-toolbar-main {
    width: 100%;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.6rem;
  }

  .review-list-item {
    flex-basis: 210px;
    min-height: 94px;
  }

  .workspace-head,
  .workspace-actions {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .workspace-flow {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .workspace-actions {
    gap: 0.7rem;
  }

  .primary-btn,
  .secondary-btn {
    width: 100%;
    justify-content: center;
  }
}
</style>
