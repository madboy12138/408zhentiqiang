<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import { getQuestionExamComponent, getQuestionTypeLabel, questionUsesOptionSelection } from '../../question-types/registry'
import ExamAnswerCard from './ExamAnswerCard.vue'
import ExamChoicePanel from './ExamChoicePanel.vue'
import ExamSubjectivePanel from './ExamSubjectivePanel.vue'
import ExamSubmitDialog from './ExamSubmitDialog.vue'
import ExamTimer from './ExamTimer.vue'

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
  submitting: {
    type: Boolean,
    default: false
  },
  autoSubmitting: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits([
  'back',
  'select-question',
  'select-option',
  'update-subjective-answer',
  'toggle-mark',
  'prev',
  'next',
  'submit'
])

const submitDialogOpen = ref(false)
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const examQuestionComponentMap = {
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
  return {
    question: props.currentQuestion,
    answer: props.currentAnswer
  }
})
const currentQuestionPanelListeners = computed(() => {
  if (questionUsesOptionSelection(props.currentQuestion?.type)) {
    return {
      'select-option': (...args) => emit('select-option', ...args)
    }
  }
  return {
    'update-subjective-answer': (...args) => emit('update-subjective-answer', ...args)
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

onMounted(() => {
  ensureMarkdownRuntime()
})

watch(
  () => props.currentQuestion?.questionUid,
  () => {
    ensureMarkdownRuntime()
  }
)
</script>

<template>
  <section class="exam-shell">
    <header class="exam-shell-head">
      <div class="exam-head-copy">
        <div class="exam-head-row">
          <button type="button" class="page-back-btn" @click="emit('back')">
            <svg class="back-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path d="M11.5 5.5L7 10l4.5 4.5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            <span>返回模拟考试首页</span>
          </button>
          <h2>{{ session.year }} 年整卷模拟</h2>
        </div>
        <p>客观题自动判分，主观题会保留作答内容供你考后复盘。</p>
      </div>

      <div class="exam-head-actions">
        <div class="exam-progress-chip">
          <span>已作答</span>
          <strong>{{ answeredCount }}/{{ questions.length }}</strong>
        </div>
        <ExamTimer :remaining-seconds="remainingSeconds" />
        <button type="button" class="submit-head-btn" @click="openSubmitDialog()">交卷</button>
      </div>
    </header>

    <div class="exam-shell-layout">
      <aside class="exam-sidebar">
        <ExamAnswerCard
          :questions="questions"
          :current-question-uid="currentQuestion?.questionUid || ''"
          :answers-by-uid="answersByUid"
          @select="(questionUid) => emit('select-question', questionUid)"
        />

        <div class="exam-side-summary">
          <div>
            <span>已标记</span>
            <strong>{{ markedCount }}</strong>
          </div>
          <div>
            <span>待完成</span>
            <strong>{{ Math.max(questions.length - answeredCount, 0) }}</strong>
          </div>
        </div>
      </aside>

      <section v-if="currentQuestion" class="exam-question-panel">
        <header class="question-panel-head">
          <div class="question-head-copy">
            <span class="question-order">{{ currentQuestionNumberText }}</span>
            <h3>{{ currentQuestion.title || '题目作答区' }}</h3>
          </div>
          <div class="question-head-side">
            <div class="question-meta">
              <span class="meta-chip">{{ currentQuestion.subjectLabel || currentQuestion.subject }}</span>
              <span class="meta-chip">{{ currentQuestionTypeLabel }}</span>
            </div>
            <p v-if="saveErrorText || saveMessage" class="save-status" :class="{ error: saveErrorText }">
              {{ saveErrorText || saveMessage }}
            </p>
          </div>
        </header>

        <div class="exam-question-scroll">
          <article class="exam-stem markdown-content" v-html="renderMarkdown(currentQuestion.stem)"></article>

          <component :is="currentQuestionPanelComponent" v-bind="currentQuestionPanelProps" v-on="currentQuestionPanelListeners" />
        </div>

        <footer class="exam-bottom-bar">
          <div class="exam-bottom-left">
            <button type="button" class="ghost-btn" :disabled="!canGoPrev" @click="emit('prev')">上一题</button>
            <button type="button" class="ghost-btn" @click="emit('toggle-mark', currentQuestion.questionUid)">
              {{ isCurrentQuestionMarked ? '取消标记' : '标记本题' }}
            </button>
          </div>

          <div class="exam-bottom-right">
            <span class="progress-inline">{{ currentProgressText }}</span>
            <button type="button" class="primary-btn" :disabled="!canGoNext" @click="emit('next')">下一题</button>
          </div>
        </footer>
      </section>
    </div>

    <div v-if="autoSubmitting" class="exam-auto-submit-tip" role="status" aria-live="polite">
      考试已到时，正在自动保存并交卷...
    </div>

    <ExamSubmitDialog
      :is-open="submitDialogOpen"
      :answered-count="answeredCount"
      :total-count="questions.length"
      :marked-count="markedCount"
      :submitting="submitting"
      :timed-out="autoSubmitting"
      @close="closeSubmitDialog"
      @confirm="confirmSubmit"
    />
  </section>
</template>

<style scoped>
.exam-shell {
  display: grid;
  gap: 0.9rem;
}

.exam-shell-head {
  border-radius: 24px;
  background:
    radial-gradient(circle at top left, rgba(37, 99, 235, 0.12), transparent 38%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 252, 0.96) 100%);
  box-shadow: 0 22px 44px rgba(15, 23, 42, 0.07);
  padding: 0.96rem 1.08rem 1rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.exam-head-row {
  display: flex;
  align-items: center;
  gap: 0.62rem;
  flex-wrap: wrap;
}

.exam-head-copy h2 {
  margin: 0;
  color: #0f172a;
  font-size: 1.22rem;
  line-height: 1.2;
}

.exam-head-copy p {
  margin: 0.42rem 0 0;
  color: #475569;
  line-height: 1.62;
  font-size: 0.89rem;
}

.page-back-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  border-radius: 10px;
  border: none;
  background: transparent;
  color: #64748b;
  cursor: pointer;
  min-height: 2.125rem;
  padding: 0.42rem 0.64rem;
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1;
  transition:
    background-color 0.2s ease,
    color 0.2s ease,
    opacity 0.2s ease;
}

.page-back-btn:hover {
  background: rgba(226, 232, 240, 0.72);
  color: #0f172a;
}

.back-icon {
  width: 0.95rem;
  height: 0.95rem;
  flex-shrink: 0;
}

.exam-head-actions {
  display: flex;
  flex-wrap: nowrap;
  justify-content: flex-end;
  align-items: center;
  gap: 0.45rem;
  padding: 0.34rem;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.74);
  box-shadow: inset 0 0 0 1px rgba(219, 227, 238, 0.72), 0 14px 28px rgba(15, 23, 42, 0.06);
}

.exam-progress-chip {
  display: inline-grid;
  gap: 0.12rem;
  border-radius: 16px;
  background: #f8fafc;
  padding: 0.55rem 0.78rem;
  min-width: 5.8rem;
}

.exam-progress-chip span {
  color: #64748b;
  font-size: 0.72rem;
  font-weight: 700;
}

.exam-progress-chip strong {
  color: #0f172a;
  font-size: 1rem;
}

.submit-head-btn,
.ghost-btn,
.primary-btn {
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
}

.submit-head-btn,
.primary-btn {
  border: 1px solid #2563eb;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow: 0 10px 18px rgba(37, 99, 235, 0.16);
}

.submit-head-btn {
  padding: 0.64rem 1rem;
}

.exam-shell-layout {
  display: grid;
  grid-template-columns: minmax(280px, 320px) minmax(0, 1fr);
  gap: 0.9rem;
  min-width: 0;
}

.exam-sidebar {
  display: grid;
  grid-template-rows: minmax(0, 1fr) auto;
  align-self: start;
  gap: 0.75rem;
  position: sticky;
  top: 0.9rem;
  max-height: calc(100vh - 1.8rem);
  min-height: 0;
  overflow: hidden;
}

.exam-side-summary {
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.96);
  padding: 0.88rem 0.95rem;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.7rem;
  box-shadow: 0 14px 30px rgba(15, 23, 42, 0.06);
}

.exam-side-summary span {
  color: #64748b;
  font-size: 0.76rem;
}

.exam-side-summary strong {
  display: block;
  margin-top: 0.18rem;
  color: #0f172a;
  font-size: 1.08rem;
}

.exam-question-panel {
  min-width: 0;
  border-radius: 24px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.99) 0%, rgba(248, 250, 252, 0.98) 100%);
  display: flex;
  flex-direction: column;
  min-height: 72vh;
  max-height: calc(100vh - 1.8rem);
  overflow: hidden;
  box-shadow: 0 24px 48px rgba(15, 23, 42, 0.08);
}

.question-panel-head {
  padding: 1.15rem 1.2rem 0.75rem;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.question-order {
  display: inline-flex;
  align-items: center;
  padding: 0.28rem 0.58rem;
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 0.76rem;
  font-weight: 700;
}

.question-head-copy {
  min-width: 0;
}

.question-panel-head h3 {
  margin: 0.5rem 0 0;
  color: #0f172a;
  font-size: 1.06rem;
}

.question-head-side {
  display: grid;
  justify-items: end;
  gap: 0.55rem;
}

.question-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.42rem;
}

.meta-chip {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.38rem 0.7rem;
  background: #f1f5f9;
  color: #475569;
  font-size: 0.74rem;
  font-weight: 700;
}

.save-status {
  margin: 0;
  color: #64748b;
  font-size: 0.78rem;
  line-height: 1.5;
  text-align: right;
}

.save-status.error {
  color: #b91c1c;
}

.exam-question-scroll {
  flex: 1;
  padding: 0.4rem 1.2rem 0.8rem;
  overflow: auto;
}

.exam-stem {
  color: #1f2937;
  font-size: 1.12rem;
  font-weight: 600;
  line-height: 1.95;
  letter-spacing: 0.01em;
}

.exam-bottom-bar {
  position: sticky;
  bottom: 0;
  z-index: 2;
  border-top: 1px solid #e2e8f0;
  background: rgba(255, 255, 255, 0.98);
  box-shadow: 0 -12px 28px rgba(15, 23, 42, 0.05);
  padding: 0.9rem 1.1rem 1rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.exam-bottom-left,
.exam-bottom-right {
  display: flex;
  align-items: center;
  gap: 0.55rem;
}

.ghost-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #334155;
  padding: 0.52rem 0.9rem;
}

.ghost-btn:disabled,
.primary-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  box-shadow: none;
}

.primary-btn {
  padding: 0.52rem 0.9rem;
}

.progress-inline {
  color: #64748b;
  font-size: 0.8rem;
  font-weight: 700;
}

.exam-auto-submit-tip {
  border: 1px solid #fecaca;
  border-radius: 16px;
  background: #fff1f2;
  color: #b91c1c;
  padding: 0.8rem 0.95rem;
  font-size: 0.86rem;
  font-weight: 700;
}

.markdown-content :deep(p) {
  margin: 0.4rem 0;
  color: #334155;
  font-size: 1rem;
  line-height: 1.82;
}

.markdown-content :deep(pre) {
  margin: 0.7rem 0;
  padding: 0.9rem 1rem;
  border-radius: 14px;
  border: 1px solid #dbe3ee;
  background: #f8fbff;
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  margin: 0.55rem auto;
  border-radius: 14px;
  box-shadow: none;
}

.markdown-content :deep(p:has(img)) {
  margin: 0.9rem 0;
  padding: 1rem;
  border-radius: 18px;
  background: #f8fafc;
}

.markdown-content :deep(code:not(pre code)) {
  background: #eef4ff;
  border-radius: 6px;
  padding: 0.08rem 0.32rem;
}

@media (max-width: 1100px) {
  .exam-shell-layout {
    grid-template-columns: 1fr;
  }

  .exam-sidebar {
    position: static;
    max-height: none;
    overflow: visible;
  }

  .exam-question-panel {
    max-height: none;
  }
}

@media (max-width: 720px) {
  .exam-shell-head,
  .question-panel-head,
  .exam-bottom-bar {
    flex-direction: column;
    align-items: flex-start;
  }

  .exam-head-actions,
  .question-meta,
  .exam-bottom-left,
  .exam-bottom-right {
    width: 100%;
    justify-content: flex-start;
  }

  .exam-head-actions {
    flex-wrap: wrap;
  }

  .question-head-side {
    width: 100%;
    justify-items: start;
  }

  .save-status {
    text-align: left;
  }

  .submit-head-btn,
  .ghost-btn,
  .primary-btn {
    min-height: 2.4rem;
  }

  .exam-bottom-bar {
    align-items: stretch;
  }

  .exam-bottom-right {
    justify-content: space-between;
  }
}
</style>
