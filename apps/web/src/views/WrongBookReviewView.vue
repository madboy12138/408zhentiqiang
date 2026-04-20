<script setup>
import { computed, reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import LearningBackButton from '../components/LearningBackButton.vue'
import ReviewWorkspaceHeader from '../components/review/ReviewWorkspaceHeader.vue'
import ReviewWorkspaceNavFooter from '../components/review/ReviewWorkspaceNavFooter.vue'
import ReviewWorkspaceShell from '../components/review/ReviewWorkspaceShell.vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { useWrongBookPageData } from '../composables/pages/useWrongBookPageData'
import QuestionDrawerBlankPanel from '../components/question-drawer/QuestionDrawerBlankPanel.vue'
import QuestionDrawerChoicePanel from '../components/question-drawer/QuestionDrawerChoicePanel.vue'
import QuestionDrawerSubjectivePanel from '../components/question-drawer/QuestionDrawerSubjectivePanel.vue'
import { getLearningSectionConfig } from '../constants/subjectConfig'
import { normalizeExamCode } from '../router/examRouteContext'
import {
  buildWrongBookLocation,
  buildWrongBookReviewLocation,
  normalizeWrongBookSubject,
  WRONG_BOOK_ALL_SUBJECT
} from '../router/wrongBookRouteContext'
import { navigateBackOrReplace } from '../router/backNavigation'
import { getQuestionStatusLabel, getWrongBookStatusMeta, normalizeQuestionStatus } from '../utils/questionStatus'
import { reviewPointLine, reviewSecondaryLine } from '../utils/examReviewPresentation'
import { questionUsesFormulaSubmission, questionUsesOptionSelection, questionUsesTextSubmission } from '../question-types/registry'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'

const route = useRoute()
const router = useRouter()
const { currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const replaySubmittedByKey = reactive({})
const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
const sectionConfig = computed(() => getLearningSectionConfig(selectedExamCode.value))

const {
  practiceBridge,
  wrongBookBridge,
  wrongCollectedQuestions
} = useWrongBookPageData(selectedExamCode)

const activeSubject = computed(() => normalizeWrongBookSubject(route.query.section, selectedExamCode.value))
const activeSubjectLabel = computed(() => {
  if (activeSubject.value === WRONG_BOOK_ALL_SUBJECT) return '全部错题'
  return sectionConfig.value.find((subject) => subject.key === activeSubject.value)?.name || '当前分类'
})
const reviewQuestions = computed(() => {
  if (activeSubject.value === WRONG_BOOK_ALL_SUBJECT) return wrongCollectedQuestions.value
  return wrongCollectedQuestions.value.filter((question) => question.subject === activeSubject.value)
})
const selectedQuestionUid = computed(() => String(route.query.questionUid || '').trim())
const currentQuestion = computed(() => {
  return reviewQuestions.value.find((question) => question.questionUid === selectedQuestionUid.value) || null
})
const currentIndex = computed(() => {
  if (!currentQuestion.value) return -1
  return reviewQuestions.value.findIndex((question) => question.questionUid === currentQuestion.value.questionUid)
})
const hasPrev = computed(() => currentIndex.value > 0)
const hasNext = computed(() => currentIndex.value >= 0 && currentIndex.value < reviewQuestions.value.length - 1)
const progressText = computed(() => {
  if (!reviewQuestions.value.length || currentIndex.value < 0) return '0 / 0'
  return `${currentIndex.value + 1} / ${reviewQuestions.value.length}`
})
const shouldCollapseReviewRail = computed(() => reviewQuestions.value.length <= 1)
const shouldShowWorkflowFooter = computed(() => reviewQuestions.value.length > 1)
const currentQuestionKey = computed(() => practiceBridge.questionKey(currentQuestion.value))
const currentSelectedOption = computed(() => {
  if (!currentQuestion.value) return ''
  return practiceBridge.selectedOptionFor(currentQuestion.value)
})
const currentSubjectiveDraft = computed(() => {
  if (!currentQuestion.value) return ''
  return practiceBridge.subjectiveDraftFor(currentQuestion.value)
})
const currentSubjectiveAnswer = computed(() => {
  if (!currentQuestion.value) return ''
  return practiceBridge.subjectiveAnswerFor(currentQuestion.value)
})
const currentSubmissionMeta = computed(() => {
  if (!currentQuestion.value) return null
  return practiceBridge.submissionMetaFor(currentQuestion.value)
})
const currentSubmissionSyncState = computed(() => {
  if (!currentQuestion.value) return 'idle'
  return practiceBridge.submissionSyncStateFor(currentQuestion.value)
})
const currentSubmissionSyncError = computed(() => {
  if (!currentQuestion.value) return ''
  return practiceBridge.submissionSyncErrorFor(currentQuestion.value)
})
const currentSubmissionTimeText = computed(() => {
  const submittedAt = Number(currentSubmissionMeta.value?.submittedAt || 0)
  if (!submittedAt) return ''
  return new Date(submittedAt).toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
})
const currentSubmitted = computed(() => {
  if (!currentQuestionKey.value) return false
  return replaySubmittedByKey[currentQuestionKey.value] === true
})
const currentShowAnalysis = computed(() => {
  if (!currentQuestion.value || !currentSubmitted.value) return false
  return practiceBridge.analysisVisibleFor(currentQuestion.value)
})
const currentStatusLabel = computed(() => {
  if (!currentQuestion.value) return '未做'
  return getWrongBookStatusMeta(currentQuestion.value.status).label
})
const currentStatusTone = computed(() => {
  if (!currentQuestion.value) return 'unanswered'
  return getWrongBookStatusMeta(currentQuestion.value.status).tone
})
const currentKnowledgeLine = computed(() => {
  if (!currentQuestion.value) return ''
  const pointLabel = reviewPointLine(currentQuestion.value)
  if (pointLabel && pointLabel !== '未标注知识点') return pointLabel
  return currentQuestion.value.subjectLabel || activeSubjectLabel.value
})
const submitDisabled = computed(() => {
  if (!currentQuestion.value) return true
  if (questionUsesOptionSelection(currentQuestion.value.type)) {
    return !currentSelectedOption.value
  }
  if (questionUsesTextSubmission(currentQuestion.value.type)) {
    return !String(currentSubjectiveDraft.value || '').trim()
  }
  return true
})
const currentHeaderChips = computed(() => {
  if (!currentQuestion.value) return []
  return [
    {
      key: 'subject',
      text: currentQuestion.value.subjectLabel || activeSubjectLabel.value,
      className: 'meta-chip'
    },
    {
      key: 'knowledge',
      text: currentKnowledgeLine.value,
      tone: 'outline',
      className: 'meta-chip'
    },
    {
      key: 'status',
      text: currentStatusLabel.value,
      className: `meta-chip`
    },
    {
      key: 'wrong-count',
      text: `错误 ${currentQuestion.value.wrongCount} 次`,
      tone: 'warning',
      className: 'meta-chip'
    }
  ]
})

watch(
  () => reviewQuestions.value.map((question) => question.questionUid).join('::'),
  () => {
    const firstQuestionUid = reviewQuestions.value[0]?.questionUid || ''
    if (!reviewQuestions.value.length) return
    if (currentQuestion.value) return
    router.replace(buildWrongBookReviewLocation({
      examCode: selectedExamCode.value,
      section: activeSubject.value,
      questionUid: firstQuestionUid
    }))
  },
  { immediate: true }
)

watch(
  currentQuestionKey,
  (nextKey) => {
    if (!nextKey) return
    if (!(nextKey in replaySubmittedByKey)) {
      replaySubmittedByKey[nextKey] = false
    }
  },
  { immediate: true }
)

watch(
  () => currentQuestion.value?.questionUid,
  () => {
    ensureMarkdownRuntime()
  },
  { immediate: true }
)

function navigateToQuestion(questionUid) {
  router.replace(buildWrongBookReviewLocation({
    examCode: selectedExamCode.value,
    section: activeSubject.value,
    questionUid
  }))
}

function goBackToList() {
  navigateBackOrReplace(router, buildWrongBookLocation({ examCode: selectedExamCode.value, section: activeSubject.value }))
}

function handlePrev() {
  if (!hasPrev.value) return
  navigateToQuestion(reviewQuestions.value[currentIndex.value - 1].questionUid)
}

function handleNext() {
  if (!hasNext.value) {
    goBackToList()
    return
  }
  navigateToQuestion(reviewQuestions.value[currentIndex.value + 1].questionUid)
}

function handleSelectOption(optionKey) {
  if (!currentQuestion.value || currentSubmitted.value) return
  practiceBridge.setChoiceFor(currentQuestion.value, optionKey)
}

function handleUpdateSubjectiveDraft(nextText) {
  if (!currentQuestion.value) return
  practiceBridge.setSubjectiveDraftFor(currentQuestion.value, nextText)
}

function handleSubmit() {
  if (!currentQuestion.value || submitDisabled.value) return

  const submitted = practiceBridge.submitForQuestion(currentQuestion.value, wrongBookBridge.markWrongCollectionByKey, {
    subjectiveAnswer: questionUsesTextSubmission(currentQuestion.value.type)
      ? String(currentSubjectiveDraft.value || '').trim()
      : ''
  })

  if (submitted && currentQuestionKey.value) {
    replaySubmittedByKey[currentQuestionKey.value] = true
  }
}

function handleToggleAnalysis() {
  if (!currentQuestion.value || !currentSubmitted.value) return
  practiceBridge.toggleAnalysisFor(currentQuestion.value)
}

function handleRetrySubmit() {
  if (!currentQuestion.value) return
  practiceBridge.retrySubmissionForQuestion(currentQuestion.value)
}

async function handleRemoveCurrentQuestion() {
  if (!currentQuestion.value) return
  const nextQuestion = reviewQuestions.value[currentIndex.value + 1] || reviewQuestions.value[currentIndex.value - 1] || null
  const result = await wrongBookBridge.toggleWrongByKey(currentQuestion.value)
  if (result?.ok === false) return

  if (nextQuestion?.questionUid) {
    navigateToQuestion(nextQuestion.questionUid)
    return
  }

  goBackToList()
}
</script>

<template>
  <section class="wrong-book-review-view" :style="currentExamAccentStyle">
    <ReviewWorkspaceShell
      :has-items="Boolean(reviewQuestions.length)"
      :has-workspace="Boolean(currentQuestion)"
      toolbar-class="review-toolbar"
      layout-class="review-layout"
      list-class="review-list"
      workspace-class="review-workspace"
      empty-class="review-empty"
      :show-list="!shouldCollapseReviewRail"
    >
      <template #toolbar>
        <div class="wrong-book-review-toolbar-main">
          <div class="wrong-book-review-toolbar-row">
            <LearningBackButton class="page-back-btn" label="返回错题中心" @click="goBackToList" />
            <h2>错题中心 · 错题复盘</h2>
          </div>
          <p>{{ activeSubjectLabel }} · {{ reviewQuestions.length }} 题 · {{ progressText }}</p>
        </div>
        <button
          v-if="currentQuestion"
          type="button"
          class="wrong-book-remove-current secondary-btn"
          @click="handleRemoveCurrentQuestion"
        >
          移出错题中心
        </button>
      </template>

      <template #empty>
        <div class="wrong-book-review-empty-copy">
          <strong>错题中心暂无可复盘题目</strong>
          <button type="button" class="primary-btn" @click="goBackToList">返回错题中心</button>
        </div>
      </template>

      <template #list>
        <button
          v-for="question in reviewQuestions"
          :key="question.questionUid"
          type="button"
          class="review-list-item"
          :class="{ active: currentQuestion?.questionUid === question.questionUid }"
          @click="navigateToQuestion(question.questionUid)"
        >
          <div class="review-item-top">
            <div class="review-item-title-line">
              <span class="result-dot" :class="`tone-${normalizeQuestionStatus(question.status)}`"></span>
              <strong>{{ question.year }} 年第 {{ question.id }} 题</strong>
            </div>
            <span class="review-item-status" :class="`tone-${normalizeQuestionStatus(question.status)}`">
              {{ getQuestionStatusLabel(question.status) }}
            </span>
          </div>
          <p class="review-item-title">{{ question.title }}</p>
          <p class="review-item-subline">{{ reviewSecondaryLine(question) }}</p>
        </button>
      </template>

      <template #workspace>
        <header class="workspace-head">
          <ReviewWorkspaceHeader
            :order-text="`第 ${currentQuestion.id} 题`"
            order-class="question-order"
            :title="currentQuestion.title"
            meta-class="workspace-meta"
            :chips="currentHeaderChips"
            aside-class="wrong-book-review-time"
            :aside-text="`最近触发 ${currentQuestion.wrongLastTriggeredText}`"
          />
        </header>

        <div class="workspace-flow">
          <article class="review-block stem-block">
            <h4>题干</h4>
            <div class="markdown-content" v-html="renderMarkdown(currentQuestion.stem)"></div>
          </article>

          <article class="review-block">
            <h4>作答区</h4>

            <QuestionDrawerChoicePanel
              v-if="questionUsesOptionSelection(currentQuestion.type)"
              :options="currentQuestion.options || []"
              :selected-option="currentSelectedOption"
              :is-submitted="currentSubmitted"
              :correct-answer="currentQuestion.answer"
              :can-select="true"
              :render-markdown="renderMarkdown"
              :is-correct="currentSelectedOption === currentQuestion.answer"
              @select="handleSelectOption"
            />

            <QuestionDrawerBlankPanel
              v-else-if="questionUsesFormulaSubmission(currentQuestion.type)"
              :is-logged-in="true"
              :draft-text="currentSubjectiveDraft"
              :draft-hint="currentSubmitted ? '已提交，可修改后重交。' : '修改后可重新提交。'"
              :character-count="String(currentSubjectiveDraft || '').length"
              :submission-summary="currentSubmissionTimeText ? `最近提交于 ${currentSubmissionTimeText}` : '未提交'"
              :can-resubmit="false"
              :submit-disabled="submitDisabled"
              :has-latest-answer="Boolean(String(currentSubjectiveAnswer || '').trim())"
              :latest-answer="currentSubjectiveAnswer"
              :render-markdown="renderMarkdown"
              @update-draft="handleUpdateSubjectiveDraft"
            />

            <QuestionDrawerSubjectivePanel
              v-else
              :is-logged-in="true"
              :draft-text="currentSubjectiveDraft"
              :draft-hint="currentSubmitted ? '已提交，可修改后重交。' : '修改后可重新提交。'"
              :character-count="String(currentSubjectiveDraft || '').length"
              :max-length="5000"
              :submission-summary="currentSubmissionTimeText ? `最近提交于 ${currentSubmissionTimeText}` : '未提交'"
              :can-resubmit="false"
              :submit-disabled="submitDisabled"
              :has-latest-answer="Boolean(String(currentSubjectiveAnswer || '').trim())"
              :latest-answer="currentSubjectiveAnswer"
              :render-markdown="renderMarkdown"
              @update-draft="handleUpdateSubjectiveDraft"
            />

            <div class="workspace-actions">
              <button
                type="button"
                class="primary-btn"
                :disabled="submitDisabled"
                @click="handleSubmit"
              >
                {{ questionUsesOptionSelection(currentQuestion.type) ? '提交答案' : '提交作答' }}
              </button>
              <button
                v-if="currentSubmitted"
                type="button"
                class="secondary-btn"
                @click="handleToggleAnalysis"
              >
                {{ currentShowAnalysis ? '收起解析' : '查看解析' }}
              </button>
            </div>

            <div
              v-if="currentSubmitted && ['syncing', 'synced', 'failed'].includes(currentSubmissionSyncState)"
              class="wrong-book-sync-tip"
              :class="`state-${currentSubmissionSyncState}`"
              role="status"
            >
              <span v-if="currentSubmissionSyncState === 'syncing'">同步中...</span>
              <span v-else-if="currentSubmissionSyncState === 'synced'">已同步</span>
              <span v-else>{{ currentSubmissionSyncError || '同步失败，请重试' }}</span>
              <button
                v-if="currentSubmissionSyncState === 'failed'"
                type="button"
                class="secondary-btn"
                @click="handleRetrySubmit"
              >
                重试
              </button>
            </div>
          </article>

          <article v-if="currentSubmitted && currentShowAnalysis" class="review-block analysis-block">
            <h4>解析</h4>
            <div class="markdown-content" v-html="renderMarkdown(currentQuestion.analysis || '暂无解析。')"></div>
          </article>
        </div>

        <ReviewWorkspaceNavFooter
          v-if="shouldShowWorkflowFooter"
          root-class="workspace-footer"
          prev-class="secondary-btn"
          next-class="primary-btn"
          prev-text="上一题"
          :next-text="hasNext ? '下一题' : '完成本组复盘'"
          :progress-text="progressText"
          :can-prev="hasPrev"
          @prev="handlePrev"
          @next="handleNext"
        />
      </template>
    </ReviewWorkspaceShell>
  </section>
</template>

<style scoped>
.wrong-book-review-view {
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
  background: var(--learn-page-bg, #ffffff);
}

.wrong-book-review-view :deep(.review-workspace-shell) {
  max-width: 1200px;
  width: 100%;
}

.wrong-book-review-view :deep(.review-layout) {
  border-radius: var(--learn-radius-xl);
  overflow: hidden;
  border: 1px solid var(--review-shell-border);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.74) 0%, rgba(248, 250, 252, 0.64) 100%);
  box-shadow: var(--learn-panel-shadow);
  backdrop-filter: blur(20px);
  min-height: 0;
}

.wrong-book-review-view :deep(.review-list) {
  padding-top: 0.5rem;
  padding-bottom: 0.5rem;
  border-right: 1px solid var(--learn-line-soft);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.72) 0%, rgba(248, 250, 252, 0.68) 100%);
  backdrop-filter: blur(16px);
}

.wrong-book-review-view :deep(.review-workspace-shell-workspace.review-workspace) {
  min-height: 0;
  overflow: hidden;
}

.wrong-book-review-toolbar-main {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  flex: 1 1 auto;
  min-width: 0;
}

.wrong-book-review-toolbar-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.wrong-book-review-toolbar-row h2 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 1.22rem;
  line-height: 1.2;
}

.wrong-book-review-toolbar-main p {
  margin: 0;
  color: var(--learn-text-muted);
  font-size: 0.84rem;
}

.wrong-book-remove-current {
  margin-left: auto;
}

.wrong-book-review-empty-copy {
  display: grid;
  justify-items: center;
  gap: 0.85rem;
  text-align: center;
  padding: 2rem 0.4rem;
}

.wrong-book-review-empty-copy strong {
  color: var(--learn-text-strong);
  font-size: 1.1rem;
}

.primary-btn {
  border-radius: 8px;
  font-size: 0.82rem;
  font-weight: 700;
  border: 1px solid transparent;
  background: linear-gradient(135deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  color: #ffffff;
  cursor: pointer;
  padding: 0.6rem 1rem;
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
  padding: 0.6rem 1rem;
  box-shadow: var(--learn-panel-shadow-xs);
  transition: background-color 0.18s ease;
}

.secondary-btn:hover {
  background: rgba(255, 255, 255, 0.98);
}

.secondary-btn:disabled {
  cursor: wait;
  opacity: 0.64;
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
    radial-gradient(circle at top left, color-mix(in srgb, var(--card-accent, #3b82f6) 10%, transparent 90%), transparent 42%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(239, 246, 255, 0.9) 100%);
  box-shadow: var(--learn-panel-shadow-xs);
}

.review-list-item.active::before {
  background: linear-gradient(180deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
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

.result-dot.tone-correct, .result-dot.tone-mastered {
  background: var(--status-correct-text, #15803d);
}

.result-dot.tone-wrong, .result-dot.tone-failed {
  background: var(--status-wrong-text, #be123c);
}

.result-dot.tone-pending {
  background: #ddb46f;
}

.result-dot.tone-reviewed {
  background: #7aa7eb;
}

.result-dot.tone-unanswered, .result-dot.tone-idle {
  background: var(--learn-text-soft);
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
  color: var(--card-accent-strong, #1d4ed8);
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

.review-item-status.tone-correct, .review-item-status.tone-mastered {
  background: var(--status-correct-bg, #f0fdf4);
  color: var(--status-correct-text, #15803d);
}

.review-item-status.tone-wrong, .review-item-status.tone-failed {
  background: var(--status-wrong-bg, #fff1f2);
  color: var(--status-wrong-text, #be123c);
}

.review-item-status.tone-unanswered, .review-item-status.tone-idle {
  background: rgba(255, 255, 255, 0.72);
  color: var(--learn-text-soft);
}

.review-item-status.tone-reviewed {
  background: color-mix(in srgb, var(--card-accent, #3b82f6) 8%, rgba(255, 255, 255, 0.92) 92%);
  color: var(--card-accent-strong, #1d4ed8);
}

.review-item-status.tone-pending {
  background: var(--status-answered-bg, #fffbeb);
  color: var(--status-answered-text, #b45309);
}

.review-item-title {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 0.92rem;
  line-height: 1.5;
  padding-left: 1rem;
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
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent, #3b82f6) 8%, transparent 92%), transparent 38%),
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
  background: linear-gradient(180deg, var(--card-accent, #3b82f6) 0%, var(--card-accent-strong, #1d4ed8) 100%);
  box-shadow: 0 6px 16px color-mix(in srgb, var(--card-accent, #3b82f6) 24%, transparent 76%);
}

.stem-block {
  max-height: none;
}

.analysis-block {
  flex: 0 0 auto;
  min-height: 0;
}

.workspace-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
  margin-top: 0.9rem;
}

.wrong-book-sync-tip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
  margin-top: 0.72rem;
  border: 1px solid #dbe3ee;
  border-radius: 8px;
  background: #f8fafc;
  color: #475569;
  padding: 0.58rem 0.72rem;
  font-size: 0.82rem;
}

.wrong-book-sync-tip.state-synced {
  border-color: #bbf7d0;
  background: #f0fdf4;
  color: #15803d;
}

.wrong-book-sync-tip.state-failed {
  border-color: #fecaca;
  background: #fff1f2;
  color: #be123c;
}

.markdown-content :deep(p) {
  margin: 0.28rem 0;
  color: var(--learn-text-body);
  font-size: 0.9rem;
  line-height: 1.75;
}

.markdown-content :deep(pre) {
  margin: 0.55rem 0;
  padding: 0.8rem 0.88rem;
  border-radius: var(--learn-radius-sm);
  border: 1px solid color-mix(in srgb, var(--card-accent, #3b82f6) 16%, rgba(255, 255, 255, 0.84) 84%);
  background: linear-gradient(180deg, rgba(248, 251, 255, 0.92) 0%, rgba(255, 255, 255, 0.9) 100%);
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: var(--learn-radius-sm);
}

.workspace-footer {
  border-top: 1px solid var(--learn-line-soft);
  padding: 0.95rem 1.25rem calc(0.95rem + env(safe-area-inset-bottom, 0px));
  background: rgba(255, 255, 255, 0.84);
  box-shadow: 0 -10px 24px rgba(255, 255, 255, 0.72);
  flex-shrink: 0;
  position: relative;
  z-index: 1;
  backdrop-filter: blur(18px);
}

@media (max-width: 1100px) {
  .wrong-book-review-view {
    height: auto;
    min-height: 0;
    overflow: visible;
    padding: 0.75rem;
  }

  .review-list-item {
    flex: 0 0 220px;
    min-height: 100px;
    scroll-snap-align: start;
    margin: 6px 4px 6px 8px;
  }
}

@media (max-width: 720px) {
  .workspace-actions {
    flex-direction: column;
    align-items: stretch;
  }

  .review-list-item {
    flex-basis: 210px;
    min-height: 94px;
  }

  .workspace-head,
  .workspace-footer {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .workspace-flow {
    padding-left: 0.96rem;
    padding-right: 0.96rem;
  }

  .primary-btn, .secondary-btn {
    width: 100%;
    justify-content: center;
  }
}
</style>
