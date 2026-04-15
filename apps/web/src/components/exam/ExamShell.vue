<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import { getQuestionExamComponent, getQuestionTypeLabel, questionUsesOptionSelection } from '../../question-types/registry'
import ExamAnswerCard from './ExamAnswerCard.vue'
import ExamChoicePanel from './ExamChoicePanel.vue'
import ExamSubjectivePanel from './ExamSubjectivePanel.vue'
import ExamSubmitDialog from './ExamSubmitDialog.vue'
import ExamTimer from './ExamTimer.vue'
import LearningBackButton from '../LearningBackButton.vue'
import ExamWorkspaceIllustration from '../workspace/ExamWorkspaceIllustration.vue'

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
  autoSubmitting: {
    type: Boolean,
    default: false
  },
  submitSaveProgress: {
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
  'retry-failed-saves'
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
    answer: props.currentAnswer,
    imageState: props.currentSubjectiveImageState
  }
})
const currentQuestionPanelListeners = computed(() => {
  if (questionUsesOptionSelection(props.currentQuestion?.type)) {
    return {
      'select-option': (...args) => emit('select-option', ...args)
    }
  }
  return {
    'update-subjective-answer-mode': (...args) => emit('update-subjective-answer-mode', ...args),
    'update-subjective-answer': (...args) => emit('update-subjective-answer', ...args),
    'upload-subjective-answer-image': (...args) => emit('upload-subjective-answer-image', ...args)
  }
})
const durationHeadline = computed(() => {
  const assigned = Number(props.session?.durationMinutes ?? 0)
  const standard = Number(props.session?.standardDurationMinutes ?? 0)
  if (!assigned || !standard) return ''
  return `本场训练时长 ${assigned} 分钟，标准时长 ${standard} 分钟。`
})
const durationReasonSummary = computed(() => String(props.session?.durationSnapshot?.reasonSummary || ''))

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
      <div class="exam-head-main">
        <div class="exam-head-copy">
          <div class="exam-head-row">
            <LearningBackButton class="page-back-btn" label="返回真题模考首页" @click="emit('back')" />
            <span v-if="workspaceCard?.title" class="exam-workspace-pill">{{ workspaceCard.title }}</span>
          </div>
          <h2>{{ session.year }} 年真题模考</h2>
          <p class="exam-head-subtitle" v-if="workspaceCard?.subtitle">{{ workspaceCard.subtitle }}</p>
          <p>
            {{ durationHeadline || '客观题自动判分，主观题会保留作答内容供你考后复盘。' }}
            <template v-if="durationReasonSummary">{{ durationReasonSummary }}</template>
          </p>
        </div>

        <div v-if="workspaceCard?.iconKey" class="exam-head-visual" aria-hidden="true">
          <span class="exam-head-visual-halo"></span>
          <ExamWorkspaceIllustration
            :icon-key="workspaceCard.iconKey"
            :id-prefix="`exam-shell-${session.year}-${workspaceCard.title || 'workspace'}`"
            class="exam-head-illustration"
          />
        </div>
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
      @close="closeSubmitDialog"
      @confirm="confirmSubmit"
      @retry-failed-saves="emit('retry-failed-saves')"
    />
  </section>
</template>

<style scoped>
.exam-shell {
  display: grid;
  gap: 0.9rem;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.08), transparent 22%),
    linear-gradient(180deg, #f8fafc 0%, #f1f5f9 42%, #f8fafc 100%);
}

.exam-shell-head {
  border: 1px solid rgba(255, 255, 255, 0.84);
  border-radius: 28px;
  background:
    radial-gradient(circle at top left, color-mix(in srgb, var(--card-accent) 16%, #ffffff 84%), transparent 34%),
    radial-gradient(circle at 85% 18%, color-mix(in srgb, var(--card-illustration-end) 14%, #ffffff 86%), transparent 24%),
    linear-gradient(135deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.88) 56%, rgba(238, 242, 255, 0.86) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 24px 48px rgba(15, 23, 42, 0.075);
  backdrop-filter: blur(18px);
  padding: 1rem 1.12rem 1.04rem;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 1rem;
}

.exam-head-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 138px;
  gap: 1rem;
  align-items: center;
}

.exam-head-row {
  display: flex;
  align-items: center;
  gap: 0.62rem;
  flex-wrap: wrap;
}

.exam-workspace-pill {
  display: inline-flex;
  align-items: center;
  min-height: 1.9rem;
  padding: 0.26rem 0.68rem;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--card-accent) 14%, rgba(255, 255, 255, 0.86) 86%);
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
  font-size: 0.74rem;
  font-weight: 800;
}

.exam-head-copy h2 {
  margin: 0;
  color: #0f172a;
  font-size: clamp(1.24rem, 2vw, 1.42rem);
  line-height: 1.15;
  letter-spacing: -0.04em;
  background: linear-gradient(135deg, #0f172a 0%, color-mix(in srgb, var(--card-accent) 64%, #1e3a8a 36%) 58%, var(--card-illustration-end) 100%);
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
}

.exam-head-subtitle {
  margin: 0.22rem 0 0;
  color: var(--learn-text-muted);
  font-size: 0.84rem;
  line-height: 1.45;
}

.exam-head-copy p {
  margin: 0.42rem 0 0;
  color: #475569;
  line-height: 1.62;
  font-size: 0.89rem;
}

.exam-head-visual {
  position: relative;
  width: 138px;
  height: 116px;
  display: grid;
  place-items: center;
}

.exam-head-visual-halo {
  position: absolute;
  inset: 6px;
  border-radius: 999px;
  background:
    radial-gradient(circle, color-mix(in srgb, var(--card-accent) 18%, #ffffff 82%) 0%, rgba(255, 255, 255, 0.08) 56%, rgba(255, 255, 255, 0) 78%),
    radial-gradient(circle at 55% 42%, rgba(255, 255, 255, 0.9) 0%, rgba(255, 255, 255, 0.08) 28%, rgba(255, 255, 255, 0) 68%);
}

.exam-head-illustration {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 118px;
  filter: drop-shadow(0 14px 20px rgba(15, 23, 42, 0.08));
}

.exam-head-actions {
  display: flex;
  flex-wrap: nowrap;
  justify-content: flex-end;
  align-items: center;
  gap: 0.45rem;
  padding: 0.38rem;
  border-radius: 24px;
  border: 1px solid rgba(255, 255, 255, 0.76);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.72) 0%, rgba(248, 250, 252, 0.66) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 16px 28px rgba(15, 23, 42, 0.06);
}

.exam-progress-chip {
  display: inline-grid;
  gap: 0.12rem;
  border-radius: 18px;
  border: 1px solid color-mix(in srgb, var(--card-accent) 16%, rgba(255, 255, 255, 0.86) 84%);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, color-mix(in srgb, var(--card-accent) 8%, #ffffff 92%) 100%);
  padding: 0.58rem 0.82rem;
  min-width: 5.8rem;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8);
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
  font-weight: 800;
  letter-spacing: -0.01em;
  cursor: pointer;
}

.submit-head-btn,
.primary-btn {
  border: 1px solid color-mix(in srgb, var(--card-accent) 42%, transparent 58%);
  background: linear-gradient(135deg, var(--card-accent) 0%, var(--card-illustration-end) 56%, var(--card-illustration-alt) 100%);
  color: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 14px 24px color-mix(in srgb, var(--card-accent) 18%, rgba(15, 23, 42, 0.04));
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
  border: 1px solid rgba(255, 255, 255, 0.8);
  border-radius: 22px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, color-mix(in srgb, var(--card-accent) 5%, #f8fafc 95%) 100%);
  padding: 0.88rem 0.95rem;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.7rem;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 16px 30px rgba(15, 23, 42, 0.055);
  backdrop-filter: blur(14px);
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
  border: 1px solid rgba(255, 255, 255, 0.84);
  border-radius: 28px;
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--card-accent) 14%, #ffffff 86%), transparent 28%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.9) 100%);
  display: flex;
  flex-direction: column;
  min-height: 72vh;
  max-height: calc(100vh - 1.8rem);
  overflow: hidden;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 24px 48px rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(18px);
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
  border: 1px solid rgba(255, 255, 255, 0.76);
  background: color-mix(in srgb, var(--card-accent) 10%, #ffffff 90%);
  color: var(--card-accent-strong);
  font-size: 0.76rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.74);
}

.question-head-copy {
  min-width: 0;
}

.question-panel-head h3 {
  margin: 0.5rem 0 0;
  color: #0f172a;
  font-size: 1.1rem;
  letter-spacing: -0.02em;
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
  border: 1px solid rgba(255, 255, 255, 0.74);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(241, 245, 249, 0.88) 100%);
  color: #475569;
  font-size: 0.74rem;
  font-weight: 800;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.74);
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
  border-top: 1px solid rgba(255, 255, 255, 0.82);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%, rgba(248, 250, 252, 0.88) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 -12px 28px rgba(15, 23, 42, 0.05);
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
  border: 1px solid rgba(226, 232, 240, 0.92);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  color: #334155;
  padding: 0.52rem 0.9rem;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.76),
    0 10px 18px rgba(148, 163, 184, 0.08);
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
  border: 1px solid rgba(254, 202, 202, 0.94);
  border-radius: 20px;
  background:
    radial-gradient(circle at top right, rgba(254, 202, 202, 0.26), transparent 26%),
    linear-gradient(180deg, rgba(255, 241, 242, 0.96) 0%, rgba(255, 255, 255, 0.92) 100%);
  color: #b91c1c;
  padding: 0.8rem 0.95rem;
  font-size: 0.86rem;
  font-weight: 700;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.72),
    0 12px 24px rgba(248, 113, 113, 0.08);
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
  border: 1px solid rgba(219, 234, 254, 0.82);
  background: linear-gradient(180deg, rgba(248, 251, 255, 0.92) 0%, rgba(255, 255, 255, 0.9) 100%);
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
  border-radius: 20px;
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.9) 0%, rgba(255, 255, 255, 0.84) 100%);
  border: 1px solid rgba(255, 255, 255, 0.78);
}

.markdown-content :deep(code:not(pre code)) {
  background: #eef4ff;
  border-radius: 6px;
  padding: 0.08rem 0.32rem;
}

@media (max-width: 1100px) {
  .exam-shell-head {
    grid-template-columns: 1fr;
  }

  .exam-head-main {
    grid-template-columns: 1fr;
  }

  .exam-head-visual {
    width: 100%;
    max-width: 138px;
    justify-self: start;
  }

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
