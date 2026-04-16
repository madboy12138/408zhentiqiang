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
  objectiveWrongBookBatchHint,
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
  footerBackText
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
      loading-text="正在加载本场考试复盘内容..."
      :action-error-text="actionErrorText"
      toolbar-class="review-toolbar"
      layout-class="review-layout"
      list-class="review-list"
      workspace-class="review-workspace"
      empty-class="review-empty"
      footer-class="review-exit-actions"
      @retry="loadReviewWorkspace"
    >
      <template #toolbar>
        <div class="review-toolbar-main">
          <div class="review-toolbar-row">
            <LearningBackButton class="page-back-btn" label="返回" @click="handleBack" />
            <span v-if="currentExamWorkspaceCard?.title" class="review-workspace-pill">{{ currentExamWorkspaceCard.title }}</span>
            <h2>考试复盘</h2>
          </div>
          <div class="review-toolbar-facts">
            <span>{{ reviewScopeLabel }}</span>
            <span>当前题量 {{ summary.totalReviewItems }}</span>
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
          <div v-if="reviewItems.length" class="review-toolbar-batch">
            <button
              type="button"
              class="batch-wrong-book-btn"
              :disabled="!canAddObjectiveWrongBookBatch"
              :aria-busy="isAddingObjectiveWrongBookBatch ? 'true' : 'false'"
              :title="objectiveWrongBookBatchHint"
              @click="addObjectiveWrongBookBatch"
            >
              {{ objectiveWrongBookBatchButtonLabel }}
            </button>
            <p>{{ objectiveWrongBookBatchHint }}</p>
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
              :title="selectedItem.title || '错题复盘区'"
              meta-class="workspace-meta"
              :chips="selectedItemHeaderChips"
            />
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
            <p v-if="retrySubjectiveOcrErrorText" class="review-action-error">{{ retrySubjectiveOcrErrorText }}</p>
            <button
              v-if="canRetrySelectedSubjectiveOcr"
              type="button"
              class="secondary-btn"
              :disabled="isRetryingSubjectiveOcr"
              @click="retrySelectedSubjectiveOcr"
            >
              {{ isRetryingSubjectiveOcr ? '正在重新识别...' : '重新识别原图' }}
            </button>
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
      </template>

      <template #empty>
        <strong>这场考试暂时没有需要复盘的题目</strong>
        <p>这次状态不错，可以直接返回结果页查看成绩，或者继续下一场模拟。</p>
      </template>

      <template #footer>
        <button type="button" class="review-exit-btn" @click="handleBack">{{ footerBackText() }}</button>
      </template>
    </ReviewWorkspaceShell>
  </section>
</template>

<style scoped>
.exam-review-view {
  --review-shell-border: #e5e7eb;
  --review-shell-surface-bg: #ffffff;
  --review-shell-toolbar-bg: #ffffff;
  --review-shell-shadow: none;
  --review-shell-layout-columns: 280px minmax(0, 1fr);
  --review-shell-layout-min-height: 600px;
  --review-shell-layout-gap: 0;
  --review-shell-gap: 1rem;
  --review-shell-list-bg: #fbfcfd;
  --review-shell-workspace-bg: #ffffff;
  --review-shell-radius: 12px;
  --review-shell-toolbar-padding: 1.1rem 1.25rem;
  --review-shell-list-padding: 0.5rem;
  --review-shell-list-gap: 0;
  --review-shell-state-padding: 1.25rem 1.35rem;
  --review-shell-error-bg: #fff7f7;
  --review-shell-error-border: #fecaca;
  --review-shell-footer-padding-top: 0;
  --brand-blue: #3b82f6;
  --brand-blue-hover: #2563eb;
  --brand-blue-quiet: #eff6ff;
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: calc(100dvh - 7.5rem);
  overflow: hidden;
  align-items: center;
  padding: 1.5rem 1.25rem 0;
  background: #f3f4f6;
}

.exam-review-view :deep(.review-workspace-shell) {
  max-width: 1200px;
  width: 100%;
}

.exam-review-view :deep(.review-layout) {
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid var(--review-shell-border);
  background: #ffffff;
}

.exam-review-view :deep(.review-list) {
  padding-top: 0.5rem;
  padding-bottom: 0.5rem;
  border-right: 1px solid #f1f5f9;
  background: #fbfcfd;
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
  border: 1px solid #bfdbfe;
  background: var(--brand-blue-quiet);
  color: #2563eb;
  font-size: 0.74rem;
  font-weight: 700;
}

.review-toolbar-row h2 {
  margin: 0;
  color: #0f172a;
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
  border: 1px solid #e5e7eb;
  background: #f3f4f6;
  padding: 0.26rem 0.56rem;
  color: #475569;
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
  border: 1px solid #dbeafe;
  border-radius: 10px;
  background: #eff6ff;
}

.batch-wrong-book-btn {
  border-radius: 6px;
  border: 1px solid transparent;
  background: var(--brand-blue);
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
  background: var(--brand-blue-hover);
}

.batch-wrong-book-btn:disabled {
  background: #d1d5db;
  color: #9ca3af;
  cursor: not-allowed;
}

.review-toolbar-batch p {
  margin: 0;
  max-width: 23rem;
  color: #64748b;
  font-size: 0.74rem;
  font-weight: 500;
  line-height: 1.45;
}

.primary-btn,
.review-exit-btn {
  border-radius: 6px;
  font-size: 0.82rem;
  font-weight: 700;
  border: 1px solid transparent;
  background: var(--brand-blue);
  color: #ffffff;
  cursor: pointer;
  padding: 0.6rem 1rem;
  transition: background-color 0.18s ease;
}

.primary-btn:hover,
.review-exit-btn:hover {
  background: var(--brand-blue-hover);
}

.primary-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.primary-btn.is-added {
  background: #10b981;
  color: #ffffff;
}

.primary-btn.is-added:not(:disabled):hover {
  background: #059669;
}

.secondary-btn {
  border: 1px solid #d1d5db;
  border-radius: 6px;
  background: #ffffff;
  color: #374151;
  cursor: pointer;
  font-size: 0.82rem;
  font-weight: 600;
  padding: 0.56rem 0.9rem;
}

.secondary-btn:hover {
  background: #f9fafb;
}

.secondary-btn:disabled {
  cursor: wait;
  opacity: 0.64;
}

.review-action-error {
  margin: 0 auto 0 0;
  color: #b91c1c;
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
  transition: background-color 0.2s ease, color 0.2s ease;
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
  background: #f1f5f9;
}

.review-list-item.active {
  background: #eff6ff;
}

.review-list-item.active::before {
  background: var(--brand-blue);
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
  background: #cbd5df;
}

.result-dot.correct {
  background: #67b483;
}

.result-dot.wrong {
  background: #e58a8a;
}

.result-dot.unanswered {
  background: #aeb8c5;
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
  color: #374151;
  font-size: 0.9rem;
  font-weight: 500;
  line-height: 1.45;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.review-list-item.active .review-item-title-line strong {
  color: #2563eb;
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
  background: #f3f4f6;
  color: #7b8794;
  font-size: 0.7rem;
  font-weight: 600;
  line-height: 1.1;
  white-space: nowrap;
}

.review-item-status.correct {
  background: #f0fdf4;
  color: #4b8f68;
}

.review-item-status.wrong {
  background: #fef2f2;
  color: #c26b6b;
}

.review-item-status.unanswered {
  background: #f3f4f6;
  color: #97a3b3;
}

.review-item-status.subjective,
.review-item-status.subjective-graded {
  background: #f0f7ff;
  color: #5d87bb;
}

.review-item-status.subjective-partial,
.review-item-status.subjective-pending {
  background: #fff7ed;
  color: #b38a52;
}

.review-item-status.subjective-failed {
  background: #fef2f2;
  color: #bc7a7a;
}

.review-item-subline {
  margin: 0;
  color: #6b7280;
  font-size: 0.75rem;
  line-height: 1.5;
  padding-left: 1rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.review-list-item.active .review-item-subline {
  color: #4b5563;
}

.workspace-head {
  padding: 1rem 1.25rem;
  border-bottom: 1px solid #e5e7eb;
  display: block;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  z-index: 20;
  background: #ffffff;
}

.workspace-static {
  display: grid;
  gap: 0.9rem;
  padding: 1.1rem 1.25rem 1rem;
  border-bottom: 1px solid #edf2f7;
  align-content: start;
  flex: 0 0 auto;
  max-height: none;
  overflow: visible;
}

.analysis-scroll {
  flex: 1 0 auto;
  padding: 1rem 1.25rem 1.1rem;
  overflow: visible;
}

.review-block {
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  background: #f8fafc;
  padding: 1rem 1.1rem;
  height: auto;
  min-height: 0;
  box-shadow: none;
}

.review-block h4 {
  margin: 0 0 0.75rem;
  color: #0f172a;
  font-size: 0.95rem;
}

.stem-block {
  max-height: none;
  overflow: visible;
}

.options-block {
  padding: 0.95rem 1rem;
  overflow: visible;
}

.review-option-list {
  display: grid;
  gap: 0.6rem;
}

.review-option-list.compact {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.55rem;
}

.review-option {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  background: #ffffff;
  padding: 0.78rem 0.95rem;
  display: flex;
  align-items: flex-start;
  gap: 0.72rem;
  transition: border-color 0.18s ease, background-color 0.18s ease;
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
  border-color: #cbd5e1;
}

.review-option.option-correct {
  border-color: #86efac;
  background: #f0fdf4;
}

.review-option.option-wrong {
  border-color: #fca5a5;
  background: #fef2f2;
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
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  background: #ffffff;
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
  border-top: 1px solid #e5e7eb;
  padding: 0.95rem 1.25rem calc(0.95rem + env(safe-area-inset-bottom, 0px));
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.75rem;
  background: #ffffff;
  box-shadow: none;
  flex-shrink: 0;
  margin-top: auto;
  position: sticky;
  bottom: 0;
  z-index: 20;
}

.markdown-content :deep(p) {
  margin: 0.28rem 0;
  color: #4b5563;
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
  border-radius: 10px;
  border: 1px solid #dbeafe;
  background: #f8fbff;
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: 10px;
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

  .workspace-static,
  .analysis-scroll {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .workspace-actions {
    gap: 0.7rem;
  }

  .primary-btn,
  .secondary-btn,
  .review-exit-btn {
    width: 100%;
    justify-content: center;
  }
}
</style>
