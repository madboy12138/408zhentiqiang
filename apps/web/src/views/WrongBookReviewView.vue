<script setup>
import { computed, reactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { useWrongBookPageData } from '../composables/pages/useWrongBookPageData'
import QuestionDrawerChoicePanel from '../components/question-drawer/QuestionDrawerChoicePanel.vue'
import QuestionDrawerSubjectivePanel from '../components/question-drawer/QuestionDrawerSubjectivePanel.vue'
import { learningSubjectConfig } from '../constants/subjectConfig'
import {
  buildWrongBookLocation,
  buildWrongBookReviewLocation,
  normalizeWrongBookSubject,
  WRONG_BOOK_ALL_SUBJECT
} from '../router/wrongBookRouteContext'
import { getQuestionStatusLabel, getWrongBookStatusMeta, normalizeQuestionStatus } from '../utils/questionStatus'
import { reviewPointLine, reviewSecondaryLine } from '../utils/examReviewPresentation'
import { questionUsesOptionSelection, questionUsesTextSubmission } from '../question-types/registry'

const route = useRoute()
const router = useRouter()
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const replaySubmittedByKey = reactive({})

const {
  practiceBridge,
  wrongBookBridge,
  wrongCollectedQuestions
} = useWrongBookPageData()

const activeSubject = computed(() => normalizeWrongBookSubject(route.query.subject))
const activeSubjectLabel = computed(() => {
  if (activeSubject.value === WRONG_BOOK_ALL_SUBJECT) return '全部错题'
  return learningSubjectConfig.find((subject) => subject.key === activeSubject.value)?.name || '当前分类'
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

watch(
  () => reviewQuestions.value.map((question) => question.questionUid).join('::'),
  () => {
    const firstQuestionUid = reviewQuestions.value[0]?.questionUid || ''
    if (!reviewQuestions.value.length) return
    if (currentQuestion.value) return
    router.replace(buildWrongBookReviewLocation({
      subject: activeSubject.value,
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
    subject: activeSubject.value,
    questionUid
  }))
}

function goBackToList() {
  router.push(buildWrongBookLocation(activeSubject.value))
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
    <header class="wrong-book-review-toolbar learn-glass-panel">
      <div class="wrong-book-review-toolbar-main">
        <button type="button" class="wrong-book-back-btn" @click="goBackToList">返回错题列表</button>
        <div>
          <h2>连续复盘</h2>
          <p>{{ activeSubjectLabel }} · {{ reviewQuestions.length }} 道题 · 当前进度 {{ progressText }}</p>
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
    </header>

    <div v-if="!reviewQuestions.length" class="wrong-book-review-empty learn-glass-panel">
      <strong>当前范围没有待复盘题</strong>
      <p>这类错题已经清空，可以返回列表继续筛选其他学科。</p>
      <button type="button" class="learn-btn learn-btn-primary" @click="goBackToList">返回错题列表</button>
    </div>

    <div v-else class="wrong-book-review-layout">
      <aside class="wrong-book-review-list learn-glass-panel">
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
      </aside>

      <section v-if="currentQuestion" class="wrong-book-review-workspace learn-glass-panel">
        <header class="wrong-book-review-head">
          <div class="wrong-book-review-head-copy">
            <span class="wrong-book-question-order">第 {{ currentQuestion.id }} 题</span>
            <h3>{{ currentQuestion.title }}</h3>
            <div class="wrong-book-review-chips">
            <span class="wrong-book-chip">{{ currentQuestion.subjectLabel || activeSubjectLabel }}</span>
            <span class="wrong-book-chip outline">{{ currentKnowledgeLine }}</span>
            <span class="wrong-book-chip" :class="`status-${currentStatusTone}`">{{ currentStatusLabel }}</span>
            <span class="wrong-book-chip warning">错误 {{ currentQuestion.wrongCount }} 次</span>
            </div>
          </div>
          <span class="wrong-book-review-time">最近触发 {{ currentQuestion.wrongLastTriggeredText }}</span>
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

            <QuestionDrawerSubjectivePanel
              v-else
              :sub-questions="currentQuestion.subQuestions || []"
              :is-logged-in="true"
              :draft-text="currentSubjectiveDraft"
              :draft-hint="currentSubmitted ? '已进入本轮复盘结果态，再次编辑后可重新提交。' : '支持多次修改后重新提交本题作答。'"
              :character-count="String(currentSubjectiveDraft || '').length"
              :max-length="5000"
              :submission-summary="currentSubmissionTimeText ? `最近提交于 ${currentSubmissionTimeText}` : '本轮复盘尚未提交'"
              :can-resubmit="false"
              :submit-disabled="submitDisabled"
              :has-latest-answer="Boolean(String(currentSubjectiveAnswer || '').trim())"
              :latest-answer="currentSubjectiveAnswer"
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
          </article>

          <article v-if="currentSubmitted && currentShowAnalysis" class="wrong-book-review-block analysis-block">
            <h4>解析</h4>
            <div class="markdown-content" v-html="renderMarkdown(currentQuestion.analysis || '这道题暂时还没有补充解析。')"></div>
          </article>
        </div>

        <footer class="wrong-book-review-footer">
          <button type="button" class="learn-btn learn-btn-secondary" :disabled="!hasPrev" @click="handlePrev">上一题</button>
          <span class="wrong-book-review-progress">{{ progressText }}</span>
          <button type="button" class="learn-btn learn-btn-primary" @click="handleNext">
            {{ hasNext ? '下一题' : '返回列表' }}
          </button>
        </footer>
      </section>
    </div>
  </section>
</template>

<style scoped>
.wrong-book-review-view {
  display: grid;
  gap: 1rem;
  min-height: calc(100dvh - 8rem);
}

.wrong-book-review-toolbar,
.wrong-book-review-list,
.wrong-book-review-workspace,
.wrong-book-review-empty {
  border-radius: 24px;
}

.wrong-book-review-toolbar {
  padding: 0.92rem 1rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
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

.wrong-book-back-btn {
  border: 1px solid var(--learn-line-soft);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--learn-text-body);
  font-size: 0.84rem;
  font-weight: 800;
  padding: 0.5rem 0.88rem;
  cursor: pointer;
}

.wrong-book-review-empty {
  display: grid;
  justify-items: center;
  gap: 0.55rem;
  text-align: center;
  padding: 3rem 1.2rem;
}

.wrong-book-review-empty strong {
  color: var(--learn-text-strong);
  font-size: 1rem;
}

.wrong-book-review-empty p {
  margin: 0;
  color: var(--learn-text-muted);
  font-size: 0.86rem;
  line-height: 1.65;
}

.wrong-book-review-layout {
  display: grid;
  grid-template-columns: minmax(280px, 320px) minmax(0, 1fr);
  gap: 1rem;
  min-height: 0;
  flex: 1 1 auto;
}

.wrong-book-review-list {
  display: grid;
  gap: 0.5rem;
  align-content: start;
  padding: 0.55rem;
  max-height: calc(100dvh - 13rem);
  overflow-y: auto;
}

.wrong-book-review-item {
  border: 1px solid transparent;
  border-radius: 18px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%, rgba(248, 250, 252, 0.82) 100%);
  padding: 0.8rem 0.88rem;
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
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
}

.wrong-book-review-item-top strong {
  color: var(--learn-text-strong);
  font-size: 0.82rem;
}

.wrong-book-review-status {
  font-size: 0.72rem;
  font-weight: 800;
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
  margin: 0.34rem 0 0;
}

.wrong-book-review-item-title {
  color: var(--learn-text-strong);
  font-size: 0.88rem;
  line-height: 1.45;
}

.wrong-book-review-item-subline {
  color: var(--learn-text-muted);
  font-size: 0.76rem;
  line-height: 1.45;
}

.wrong-book-review-workspace {
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
}

.wrong-book-review-head {
  padding: 1rem 1.1rem 0.88rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.76);
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.9rem;
}

.wrong-book-review-head-copy {
  display: grid;
  gap: 0.48rem;
}

.wrong-book-question-order {
  display: inline-flex;
  justify-self: start;
  align-items: center;
  padding: 0.26rem 0.56rem;
  border-radius: 999px;
  background: rgba(219, 234, 254, 0.86);
  color: #1d4ed8;
  font-size: 0.74rem;
  font-weight: 800;
}

.wrong-book-review-head h3 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 1.06rem;
  line-height: 1.45;
}

.wrong-book-review-time {
  color: var(--learn-text-muted);
  font-size: 0.78rem;
  white-space: nowrap;
}

.wrong-book-review-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.wrong-book-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.3rem 0.58rem;
  background: rgba(239, 246, 255, 0.92);
  color: #1d4ed8;
  font-size: 0.74rem;
  font-weight: 800;
}

.wrong-book-chip.outline {
  background: rgba(248, 250, 252, 0.92);
  color: var(--learn-text-body);
}

.wrong-book-chip.warning {
  background: rgba(241, 245, 249, 0.96);
  color: #64748b;
}

.wrong-book-chip.status-mastered {
  background: #ecfdf5;
  color: #15803d;
}

.wrong-book-chip.status-reviewed {
  background: #eff6ff;
  color: #1d4ed8;
}

.wrong-book-chip.status-pending {
  background: #fff7ed;
  color: #c2410c;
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
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.88rem 1.02rem;
  border-top: 1px solid rgba(255, 255, 255, 0.76);
}

.wrong-book-review-progress {
  color: var(--learn-text-muted);
  font-size: 0.82rem;
  font-weight: 800;
}

@media (max-width: 1100px) {
  .wrong-book-review-layout {
    grid-template-columns: 1fr;
  }

  .wrong-book-review-list {
    display: flex;
    grid-auto-flow: column;
    grid-auto-columns: 240px;
    max-height: none;
    overflow-x: auto;
    overflow-y: hidden;
  }
}

@media (max-width: 720px) {
  .wrong-book-review-toolbar,
  .wrong-book-review-head,
  .wrong-book-review-footer,
  .wrong-book-review-actions {
    flex-direction: column;
    align-items: stretch;
  }

  .wrong-book-review-time {
    white-space: normal;
  }
}
</style>
