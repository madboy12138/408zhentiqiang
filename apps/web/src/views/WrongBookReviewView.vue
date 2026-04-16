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

const route = useRoute()
const router = useRouter()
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
      className: 'wrong-book-chip'
    },
    {
      key: 'knowledge',
      text: currentKnowledgeLine.value,
      tone: 'outline',
      className: 'wrong-book-chip'
    },
    {
      key: 'status',
      text: currentStatusLabel.value,
      className: `wrong-book-chip status-${currentStatusTone.value}`
    },
    {
      key: 'wrong-count',
      text: `错误 ${currentQuestion.value.wrongCount} 次`,
      tone: 'warning',
      className: 'wrong-book-chip'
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
  <section class="wrong-book-review-view">
    <ReviewWorkspaceShell
      :has-items="Boolean(reviewQuestions.length)"
      :has-workspace="Boolean(currentQuestion)"
      toolbar-class="wrong-book-review-toolbar"
      layout-class="wrong-book-review-layout"
      list-class="wrong-book-review-list"
      workspace-class="wrong-book-review-workspace"
      empty-class="wrong-book-review-empty"
      :show-list="!shouldCollapseReviewRail"
    >
      <template #toolbar>
        <div class="wrong-book-review-toolbar-main">
          <LearningBackButton class="wrong-book-back-btn" label="返回错题列表" @click="goBackToList" />
          <div>
            <h2>错题复盘</h2>
            <p>{{ activeSubjectLabel }} · {{ reviewQuestions.length }} 题 · {{ progressText }}</p>
          </div>
        </div>
        <button
          v-if="currentQuestion"
          type="button"
          class="wrong-book-remove-current learn-btn learn-btn-secondary"
          @click="handleRemoveCurrentQuestion"
        >
          移出错题本
        </button>
      </template>

      <template #empty>
        <div class="wrong-book-review-empty-copy">
          <strong>暂无可复盘错题</strong>
          <button type="button" class="learn-btn learn-btn-primary" @click="goBackToList">返回错题列表</button>
        </div>
      </template>

      <template #list>
        <button
          v-for="question in reviewQuestions"
          :key="question.questionUid"
          type="button"
          class="wrong-book-review-item"
          :class="{ active: currentQuestion?.questionUid === question.questionUid }"
          @click="navigateToQuestion(question.questionUid)"
        >
          <div class="wrong-book-review-item-top">
            <strong>{{ question.year }} 年第 {{ question.id }} 题</strong>
            <span class="wrong-book-review-status" :class="`tone-${normalizeQuestionStatus(question.status)}`">
              {{ getQuestionStatusLabel(question.status) }}
            </span>
          </div>
          <p class="wrong-book-review-item-title">{{ question.title }}</p>
          <p class="wrong-book-review-item-subline">{{ reviewSecondaryLine(question) }}</p>
        </button>
      </template>

      <template #workspace>
        <header class="wrong-book-review-head">
          <ReviewWorkspaceHeader
            :order-text="`第 ${currentQuestion.id} 题`"
            order-class="wrong-book-question-order"
            :title="currentQuestion.title"
            :chips="currentHeaderChips"
            aside-class="wrong-book-review-time"
            :aside-text="`最近触发 ${currentQuestion.wrongLastTriggeredText}`"
          />
        </header>

        <div class="wrong-book-review-scroll">
          <article class="wrong-book-review-block">
            <h4>题干</h4>
            <div class="markdown-content" v-html="renderMarkdown(currentQuestion.stem)"></div>
          </article>

          <article class="wrong-book-review-block">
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
              :sub-questions="currentQuestion.subQuestions || []"
              :stem-text="currentQuestion.stem || ''"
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

            <div class="wrong-book-review-actions">
              <button
                type="button"
                class="learn-btn learn-btn-primary"
                :disabled="submitDisabled"
                @click="handleSubmit"
              >
                {{ questionUsesOptionSelection(currentQuestion.type) ? '提交答案' : '提交作答' }}
              </button>
              <button
                v-if="currentSubmitted"
                type="button"
                class="learn-btn learn-btn-secondary"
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
                class="learn-btn learn-btn-secondary"
                @click="handleRetrySubmit"
              >
                重试
              </button>
            </div>
          </article>

          <article v-if="currentSubmitted && currentShowAnalysis" class="wrong-book-review-block analysis-block">
            <h4>解析</h4>
            <div class="markdown-content" v-html="renderMarkdown(currentQuestion.analysis || '这道题暂时还没有补充解析。')"></div>
          </article>
        </div>

        <ReviewWorkspaceNavFooter
          v-if="shouldShowWorkflowFooter"
          root-class="wrong-book-review-footer"
          prev-class="learn-btn learn-btn-secondary"
          next-class="learn-btn learn-btn-primary"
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
  --review-shell-gap: 1rem;
  --review-shell-toolbar-padding: 0.92rem 1rem;
  --review-shell-layout-columns: minmax(280px, 320px) minmax(0, 1fr);
  --review-shell-layout-min-height: 0;
  --review-shell-layout-gap: 1rem;
  --review-shell-list-padding: 0.55rem;
  --review-shell-list-gap: 0.5rem;
  --review-shell-list-max-height: none;
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: calc(100dvh - 7.5rem);
  overflow: hidden;
}

.wrong-book-review-toolbar-main {
  display: flex;
  align-items: center;
  gap: 0.8rem;
}

.wrong-book-review-toolbar-main h2 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 1.2rem;
}

.wrong-book-review-toolbar-main p {
  margin: 0.24rem 0 0;
  color: var(--learn-text-muted);
  font-size: 0.84rem;
}

.wrong-book-review-empty-copy {
  display: grid;
  justify-items: center;
  gap: 0.55rem;
  text-align: center;
  padding: 2rem 0.4rem;
}

.wrong-book-review-empty-copy strong {
  color: var(--learn-text-strong);
  font-size: 1rem;
}

.wrong-book-review-empty-copy p {
  margin: 0;
  color: var(--learn-text-muted);
  font-size: 0.86rem;
  line-height: 1.65;
}

.wrong-book-review-item {
  border: 1px solid transparent;
  border-radius: 18px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%, rgba(248, 250, 252, 0.82) 100%);
  padding: 0.96rem 1rem;
  text-align: left;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, background-color 0.18s ease;
  box-shadow: var(--learn-panel-shadow-soft);
}

.wrong-book-review-item:hover {
  transform: translateY(-1px);
}

.wrong-book-review-item.active {
  border-color: rgba(191, 219, 254, 0.92);
  background:
    radial-gradient(circle at top left, rgba(219, 234, 254, 0.72), transparent 42%),
    linear-gradient(180deg, rgba(239, 246, 255, 0.96) 0%, rgba(244, 247, 255, 0.94) 100%);
}

.wrong-book-review-item-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.8rem;
}

.wrong-book-review-item-top strong {
  color: var(--learn-text-strong);
  font-size: 0.86rem;
  line-height: 1.45;
}

.wrong-book-review-status {
  flex: 0 0 auto;
  font-size: 0.72rem;
  font-weight: 800;
  line-height: 1.25;
}

.wrong-book-review-status.tone-correct {
  color: #15803d;
}

.wrong-book-review-status.tone-wrong {
  color: #be123c;
}

.wrong-book-review-status.tone-answered {
  color: #1d4ed8;
}

.wrong-book-review-status.tone-unanswered {
  color: #94a3b8;
}

.wrong-book-review-item-title,
.wrong-book-review-item-subline {
  margin: 0.48rem 0 0;
}

.wrong-book-review-item-title {
  color: var(--learn-text-strong);
  font-size: 0.92rem;
  line-height: 1.5;
}

.wrong-book-review-item-subline {
  color: var(--learn-text-muted);
  font-size: 0.76rem;
  line-height: 1.55;
}

.wrong-book-review-head {
  padding: 1rem 1.1rem 0.88rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.76);
}

.wrong-book-review-scroll {
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 0.88rem 1.02rem;
  display: grid;
  gap: 0.75rem;
}

.wrong-book-review-block {
  border: 1px solid rgba(255, 255, 255, 0.82);
  border-radius: 20px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(248, 250, 252, 0.88) 100%);
  padding: 0.9rem 0.96rem;
  box-shadow: var(--learn-panel-shadow-soft);
}

.wrong-book-review-block h4 {
  margin: 0 0 0.66rem;
  color: var(--learn-text-strong);
  font-size: 0.96rem;
}

.wrong-book-review-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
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

.analysis-block .markdown-content :deep(p),
.wrong-book-review-block .markdown-content :deep(p) {
  margin: 0.3rem 0;
  color: var(--learn-text-body);
  font-size: 0.92rem;
  line-height: 1.78;
}

.wrong-book-review-block .markdown-content :deep(pre) {
  margin: 0.55rem 0;
  padding: 0.8rem 0.88rem;
  border-radius: 14px;
  border: 1px solid rgba(219, 234, 254, 0.82);
  background: linear-gradient(180deg, rgba(248, 251, 255, 0.92) 0%, rgba(255, 255, 255, 0.9) 100%);
  overflow-x: auto;
}

.wrong-book-review-block .markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: 14px;
}

.wrong-book-review-footer {
  gap: 0.75rem;
  padding: 0.88rem 1.02rem;
  border-top: 1px solid rgba(255, 255, 255, 0.76);
}

@media (max-width: 1100px) {
  .wrong-book-review-view {
    --review-shell-list-padding-mobile: 0.35rem 0.1rem 0.55rem;
    height: auto;
    overflow: visible;
  }

  .wrong-book-review-item {
    flex: 0 0 240px;
    min-height: 108px;
    scroll-snap-align: start;
  }
}

@media (max-width: 720px) {
  .wrong-book-review-actions {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
