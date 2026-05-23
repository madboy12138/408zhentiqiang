<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import {
  getQuestionExamComponent,
  getQuestionTypeLabel,
  questionUsesFormulaSubmission,
  questionUsesOptionSelection
} from '../../question-types/registry'
import ExamAnswerCard from './ExamAnswerCard.vue'
import ExamAbandonDialog from './ExamAbandonDialog.vue'
import ExamBlankPanel from './ExamBlankPanel.vue'
import ExamChoicePanel from './ExamChoicePanel.vue'
import ExamSubjectivePanel from './ExamSubjectivePanel.vue'
import ExamSubmitDialog from './ExamSubmitDialog.vue'
import ExamTimer from './ExamTimer.vue'
import LearningBackButton from '../LearningBackButton.vue'

const props = defineProps({
  session: {
    type: Object,
    required: true
  },
  questions: {
    type: Array,
    required: true
  },
  currentQuestion: {
    type: Object,
    default: null
  },
  currentAnswer: {
    type: Object,
    required: true
  },
  currentIndex: {
    type: Number,
    default: 0
  },
  answersByUid: {
    type: Object,
    required: true
  },
  answeredCount: {
    type: Number,
    default: 0
  },
  markedCount: {
    type: Number,
    default: 0
  },
  remainingSeconds: {
    type: Number,
    default: 0
  },
  saveMessage: {
    type: String,
    default: ''
  },
  saveErrorText: {
    type: String,
    default: ''
  },
  currentSubjectiveImageState: {
    type: Object,
    default: () => ({})
  },
  submitting: {
    type: Boolean,
    default: false
  },
  abandoning: {
    type: Boolean,
    default: false
  },
  autoSubmitting: {
    type: Boolean,
    default: false
  },
  submitSaveProgress: {
    type: Object,
    default: () => ({})
  },
  accentStyle: {
    type: Object,
    default: () => ({})
  },
  workspaceCard: {
    type: Object,
    default: null
  }
})

const emit = defineEmits([
  'back',
  'select-question',
  'select-option',
  'update-subjective-answer-mode',
  'update-subjective-answer',
  'upload-subjective-answer-image',
  'toggle-mark',
  'prev',
  'next',
  'submit',
  'abandon',
  'retry-failed-saves'
])

const submitDialogOpen = ref(false)
const abandonDialogOpen = ref(false)
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const examQuestionComponentMap = {
  ExamBlankPanel,
  ExamChoicePanel,
  ExamSubjectivePanel
}

const currentQuestionNumberText = computed(() => {
  if (!props.currentQuestion) return ''
  return `第 ${props.currentQuestion.id} 题`
})

const currentProgressText = computed(() => {
  if (!props.questions.length) return ''
  return `${props.currentIndex + 1} / ${props.questions.length}`
})

const isCurrentQuestionMarked = computed(() => Boolean(props.currentAnswer?.isMarked))

const canGoPrev = computed(() => props.currentIndex > 0)
const canGoNext = computed(() => props.currentIndex < props.questions.length - 1)
const currentQuestionTypeLabel = computed(() => getQuestionTypeLabel(props.currentQuestion?.type))
const currentQuestionPanelComponent = computed(() => {
  return examQuestionComponentMap[getQuestionExamComponent(props.currentQuestion?.type)] || ExamChoicePanel
})
const currentQuestionPanelProps = computed(() => {
  if (!props.currentQuestion) return {}
  if (questionUsesOptionSelection(props.currentQuestion.type)) {
    return {
      question: props.currentQuestion,
      answer: props.currentAnswer,
      renderMarkdown
    }
  }
  if (questionUsesFormulaSubmission(props.currentQuestion.type)) {
    return {
      question: props.currentQuestion,
      answer: props.currentAnswer,
      renderMarkdown
    }
  }
  return {
    question: props.currentQuestion,
    answer: props.currentAnswer,
    imageState: props.currentSubjectiveImageState,
    renderMarkdown
  }
})
const currentQuestionPanelListeners = computed(() => {
  if (questionUsesOptionSelection(props.currentQuestion?.type)) {
    return {
      'select-option': (...args) => emit('select-option', ...args)
    }
  }
  if (questionUsesFormulaSubmission(props.currentQuestion?.type)) {
    return {
      'update-subjective-answer': (...args) => emit('update-subjective-answer', ...args)
    }
  }
  return {
    'update-subjective-answer-mode': (...args) => emit('update-subjective-answer-mode', ...args),
    'update-subjective-answer': (...args) => emit('update-subjective-answer', ...args),
    'upload-subjective-answer-image': (...args) => emit('upload-subjective-answer-image', ...args)
  }
})
function openSubmitDialog(timedOut = false) {
  submitDialogOpen.value = true
  if (!timedOut) return
}

function closeSubmitDialog() {
  if (props.submitting) return
  submitDialogOpen.value = false
}

function confirmSubmit() {
  emit('submit')
}

function openAbandonDialog() {
  abandonDialogOpen.value = true
}

function closeAbandonDialog() {
  if (props.abandoning) return
  abandonDialogOpen.value = false
}

function confirmAbandon() {
  emit('abandon')
}

const questionPanelRef = ref(null)

onMounted(() => {
  ensureMarkdownRuntime()
})

watch(
  () => props.currentQuestion?.questionUid,
  async () => {
    ensureMarkdownRuntime()
    // 切题后让题目滚到顶。题目区跟随整页滚动，所以滚 window 而不是内部容器。
    await nextTick()
    if (typeof window !== 'undefined' && questionPanelRef.value) {
      const target = Math.max(0, questionPanelRef.value.getBoundingClientRect().top + window.scrollY - 16)
      window.scrollTo({ top: target, behavior: 'auto' })
    }
  }
)
</script>

<template>
  <section class="exam-shell">

    <div class="exam-shell-layout">
      <aside class="exam-sidebar">
        <ExamAnswerCard
          :questions="questions"
          :current-question-uid="currentQuestion?.questionUid || ''"
          :answers-by-uid="answersByUid"
          @select="(uid) => emit('select-question', uid)"
        />

        <div class="exam-side-summary">
          <div>
            <span>已标记</span>
            <strong style="color:#f59e0b">{{ markedCount }}</strong>
          </div>
          <div>
            <span>待完成</span>
            <strong>{{ Math.max(questions.length - answeredCount, 0) }}</strong>
          </div>
        </div>

        <div class="exam-side-actions">
          <button type="button" class="abandon-side-btn" @click="openAbandonDialog()">挂起进度 / 放弃</button>
          <button type="button" class="submit-side-btn" @click="openSubmitDialog()">立即交卷</button>
        </div>
      </aside>
<section v-if="currentQuestion" ref="questionPanelRef" class="exam-question-panel">
        <header class="exam-card-header">
          <div class="exam-card-header-main">
            <div class="exam-card-header-row">
              <LearningBackButton class="page-back-btn" label="返回模考首页" @click="emit('back')" />
              <span v-if="workspaceCard?.title" class="exam-workspace-pill">{{ workspaceCard.title }}</span>
            </div>
          </div>
          <div class="exam-card-header-side">
            <div class="exam-status-box">
              <div class="exam-status-item">
                <span>已作答</span>
                <strong>{{ answeredCount }}/{{ questions.length }}</strong>
              </div>
              <div class="exam-status-item exam-status-time">
                <span>剩余时间</span>
                <ExamTimer :remaining-seconds="remainingSeconds" />
              </div>
              
            </div>
            <p v-if="saveErrorText || saveMessage" class="save-status" :class="{ error: saveErrorText }">
              {{ saveErrorText || saveMessage }}
            </p>
          </div>
        </header>

        <div class="exam-question-scroll">
          <div class="exam-question-inner">
            <header class="question-panel-head">
              <div class="question-head-copy">
                <span class="question-order">{{ currentQuestionNumberText }}</span>
              </div>
              <div class="question-meta">
                <span class="meta-chip">{{ currentQuestion.subjectLabel || currentQuestion.subject }}</span>
                <span class="meta-chip">{{ currentQuestionTypeLabel }}</span>
              </div>
            </header>

            <article class="question-desc-box markdown-content" v-html="renderMarkdown(currentQuestion.stem)"></article>

            <component :is="currentQuestionPanelComponent" v-bind="currentQuestionPanelProps" v-on="currentQuestionPanelListeners" />
          </div>
        </div>

        <footer class="bottom-action-bar">
          
          <button type="button" class="nav-btn secondary-btn" :disabled="!canGoPrev" @click="emit('prev')">上一题</button>

          <div class="bottom-action-center">
            <button type="button" class="mark-btn" @click="emit('toggle-mark', currentQuestion.questionUid)">
              {{ isCurrentQuestionMarked ? '取消标记' : '标记本题' }}
            </button>
            <span class="progress-inline">{{ currentProgressText }}</span>
          </div>

          
          <button v-show="!canGoNext" type="button" class="nav-btn primary-btn submit-final-btn" @click="openSubmitDialog()">立即交卷</button>
          <button v-show="canGoNext" type="button" class="nav-btn primary-btn" :disabled="!canGoNext" @click="emit('next')">下一题</button>

        </footer>
      </section>
    </div>

    <div v-if="autoSubmitting" class="exam-auto-submit-tip" role="status" aria-live="polite">
      考试已到时，正在保存并交卷<span v-if="submitSaveProgress?.total">（{{ submitSaveProgress.completed }}/{{ submitSaveProgress.total }}）</span>...
    </div>

    <ExamSubmitDialog
      :is-open="submitDialogOpen"
      :answered-count="answeredCount"
      :total-count="questions.length"
      :marked-count="markedCount"
      :submitting="submitting"
      :timed-out="autoSubmitting"
      :save-progress="submitSaveProgress"
      :accent-style="accentStyle"
      @close="closeSubmitDialog"
      @confirm="confirmSubmit"
      @retry-failed-saves="emit('retry-failed-saves')"
    />

    <ExamAbandonDialog
      :is-open="abandonDialogOpen"
      :answered-count="answeredCount"
      :total-count="questions.length"
      :abandoning="abandoning"
      :save-progress="submitSaveProgress"
      :accent-style="accentStyle"
      @close="closeAbandonDialog"
      @confirm="confirmAbandon"
      @retry-failed-saves="emit('retry-failed-saves')"
    />
  </section>
</template>

<style scoped>
.exam-shell {
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px;
}

.exam-shell-layout {
  display: flex;
  align-items: flex-start;
  gap: 20px;
  min-width: 0;
}

.exam-sidebar {
  width: 280px;
  flex: 0 0 280px;
  position: sticky;
  top: 20px;
  align-self: start;
  max-height: calc(100vh - 40px);
  overflow-y: auto;
  display: grid;
  gap: 20px;
  scrollbar-width: none;
}

.exam-sidebar::-webkit-scrollbar {
  display: none;
}

.exam-side-summary {
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
  border-radius: 12px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  backdrop-filter: blur(8px);
  padding: 20px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.exam-side-summary span {
  color: #8c8c8c;
  font-size: 13px;
}

.exam-side-summary strong {
  display: block;
  margin-top: 6px;
  color: #1f2937;
  font-size: 24px;
  line-height: 1.2;
}

.exam-question-panel {
  min-width: 0;
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  border: 1px solid #eaecef;
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.02);
}

.exam-card-header {
  padding: 16px 24px;
  border-bottom: 1px solid #eaecef;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: start;
  gap: 16px;
}

.exam-card-header-main {
  min-width: 0;
}

.exam-card-header-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.exam-workspace-pill {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 8px;
  border: 1px solid #dbe5ff;
  border-radius: 4px;
  background: #f0f4ff;
  color: #4f80ff;
  font-size: 12px;
  font-weight: 700;
}

.exam-card-header-side {
  display: grid;
  justify-items: end;
  align-self: start;
  gap: 10px;
}

.exam-status-box {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 16px;
  border-radius: 8px;
  background: #f0f4ff;
}

.exam-status-item {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
}

.exam-status-item span {
  color: #667085;
  font-size: 12px;
  font-weight: 600;
  line-height: 1;
}

.exam-status-item strong {
  color: #1f2937;
  font-size: 14px;
  font-weight: 700;
  line-height: 1;
}

.exam-status-time :deep(.exam-timer) {
  display: block;
  min-height: auto;
  padding: 0;
  border: none;
  background: transparent;
  box-shadow: none;
  line-height: 1;
}

.exam-status-time :deep(.timer-label) {
  display: none;
}

.exam-status-time :deep(.timer-value) {
  display: block;
  color: #1f2937;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0;
  line-height: 1;
}

.exam-head-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.abandon-head-btn,
.submit-head-btn {
  height: 32px;
  padding: 0 14px;
  border-radius: 4px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
}

.abandon-head-btn {
  border: 1px solid #fecaca;
  background: #fff1f2;
  color: #be123c;
}

.submit-head-btn {
  border: none;
  background: #4f80ff;
  color: #ffffff;
}

.save-status {
  margin: 0;
  color: #8c8c8c;
  font-size: 12px;
  line-height: 1.5;
  text-align: right;
}

.save-status.error {
  color: #b91c1c;
}

.exam-question-scroll {
  flex: 1;
  padding: 24px;
}

.exam-question-inner {
  width: 100%;
  max-width: 880px;
  margin: 0 auto;
}

.question-panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.question-head-copy {
  min-width: 0;
}

.question-order {
  display: inline-block;
  height: 24px;
  line-height: 22px;
  padding: 0 8px;
  border: 1px solid #eaecef;
  border-radius: 4px;
  color: #4f80ff;
  font-size: 12px;
  font-weight: 700;
  background: #ffffff;
}

.question-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
}

.meta-chip {
  display: inline-block;
  height: 24px;
  line-height: 22px;
  padding: 0 8px;
  border: 1px solid #eaecef;
  font-size: 12px;
  color: #4f80ff;
  border-radius: 4px;
  background: #ffffff;
}

.question-desc-box {
  background-color: #fafafa;
  border: 1px solid #f0f0f0;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 24px;
  font-size: 15px;
  color: #333333;
  line-height: 1.8;
  letter-spacing: 0.5px;
}

.bottom-action-bar {
  position: sticky;
  bottom: 0;
  z-index: 10;
  border-top: 1px solid #eaecef;
  background-color: #ffffff;
  border-radius: 0 0 8px 8px;
  padding: 16px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.bottom-action-center {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  flex: 1 1 auto;
}

.nav-btn,
.mark-btn {
  min-height: 32px;
  padding: 0 16px;
  border-radius: 4px;
  font-size: 14px;
  font-weight: 700;
  cursor: pointer;
}

.secondary-btn {
  border: 1px solid #d0d5dd;
  background: #ffffff;
  color: #344054;
}

.primary-btn,
.mark-btn {
  border: 1px solid transparent;
}

.mark-btn {
  background: #f5f8ff;
  border-color: #dbe5ff;
  color: #4f80ff;
}

.nav-btn:disabled,
.primary-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.primary-btn {
  background: #4f80ff;
  border-color: #4f80ff;
  color: #ffffff;
}

.progress-inline {
  color: #8c8c8c;
  font-size: 14px;
  font-weight: 700;
}

.exam-auto-submit-tip {
  border: 1px solid rgba(254, 202, 202, 0.94);
  border-radius: 8px;
  background: #fff7f7;
  color: #b91c1c;
  padding: 12px 14px;
  font-size: 14px;
  font-weight: 700;
  margin-top: 16px;
}

.markdown-content :deep(p),
.question-desc-box :deep(p) {
  margin: 0.4rem 0;
  color: #333333;
  font-size: 15px;
  line-height: 1.8;
}

.markdown-content :deep(pre),
.question-desc-box :deep(pre) {
  margin: 12px 0;
  padding: 14px 16px;
  border-radius: 8px;
  border: 1px solid #eaecef;
  background: #ffffff;
  overflow-x: auto;
}

.markdown-content :deep(img),
.question-desc-box :deep(img) {
  display: block;
  max-width: 100%;
  margin: 12px auto;
  border-radius: 8px;
  box-shadow: none;
}

.markdown-content :deep(p:has(img)),
.question-desc-box :deep(p:has(img)) {
  margin: 12px 0;
  padding: 12px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid #eaecef;
}

.markdown-content :deep(code:not(pre code)),
.question-desc-box :deep(code:not(pre code)) {
  background: #eef4ff;
  border-radius: 6px;
  padding: 2px 6px;
}

@media (max-width: 1100px) {
  .exam-shell-layout {
    flex-direction: column;
  }

  .exam-question-panel {
    order: 1;
  }

  .exam-sidebar {
    order: 2;
    width: 100%;
    flex-basis: auto;
    position: static;
    max-height: none;
    overflow: visible;
  }

  .exam-question-panel {
    max-height: none;
    min-height: 0;
  }

  .exam-card-header {
    align-items: flex-start;
  }
}

@media (max-width: 720px) {
  .exam-shell {
    padding: 12px;
  }

  .exam-shell-layout {
    gap: 12px;
  }

  .exam-card-header,
  .question-panel-head,
  .bottom-action-bar {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
  }

  .question-meta,
  .exam-status-box,
  .bottom-action-center {
    width: 100%;
    justify-content: flex-start;
  }

  .exam-card-header-side {
    width: 100%;
    justify-items: start;
  }

  .exam-status-box {
    width: 100%;
    justify-content: space-between;
    flex-wrap: wrap;
  }

  .save-status {
    text-align: left;
  }

  .exam-card-header,
  .exam-question-scroll,
  .bottom-action-bar {
    padding-left: 16px;
    padding-right: 16px;
  }

  .exam-question-scroll {
    padding-top: 16px;
    padding-bottom: 16px;
  }

  .bottom-action-bar {
    align-items: stretch;
  }

  .nav-btn,
  .mark-btn,
  .abandon-head-btn,
  .submit-head-btn {
    width: 100%;
    justify-content: center;
  }
}

.exam-side-actions {
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.4));
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
  border-radius: 12px;
  padding: 16px;
  backdrop-filter: blur(8px);
}
.abandon-side-btn {
  width: 100%; padding: 10px; border: 1px solid rgba(254, 202, 202, 0.5); background: rgba(255, 241, 242, 0.5); color: #be123c;
  border-radius: 8px; font-weight: 600; cursor: pointer; text-align: center;
  transition: all 0.2s ease;
}
.abandon-side-btn:hover { background: rgba(255, 228, 230, 0.8); }
.submit-side-btn {
  width: 100%; padding: 10px; border: none; background: linear-gradient(135deg, #60a5fa, #3b82f6); color: white;
  border-radius: 8px; font-weight: 700; cursor: pointer; text-align: center;
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3); transition: all 0.2s ease;
}
.submit-side-btn:hover { transform: translateY(-1px); box-shadow: 0 6px 16px rgba(59, 130, 246, 0.4); }
.submit-final-btn {
  background: linear-gradient(135deg, #60a5fa, #3b82f6) !important; color: #fff !important; font-weight: 800 !important;
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.35); border: none !important;
}
</style>
