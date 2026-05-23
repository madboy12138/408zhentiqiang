<script setup>
/**
 * QuestionDrawer
 * 题目详情抽屉，负责题干展示、作答、解析与题间导航。
 */
import { computed } from 'vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { useQuestionDrawerNav } from '../composables/useQuestionDrawerNav'
import { useQuestionDrawerState } from '../composables/useQuestionDrawerState'
import {
  getQuestionPracticeComponent,
  questionUsesFormulaSubmission,
  questionUsesOptionSelection,
  questionUsesTextSubmission
} from '../question-types/registry'
import QuestionDrawerBottomBar from './question-drawer/QuestionDrawerBottomBar.vue'
import QuestionDrawerBlankPanel from './question-drawer/QuestionDrawerBlankPanel.vue'
import QuestionDrawerChoicePanel from './question-drawer/QuestionDrawerChoicePanel.vue'
import QuestionDrawerHeader from './question-drawer/QuestionDrawerHeader.vue'
import QuestionDrawerSubjectivePanel from './question-drawer/QuestionDrawerSubjectivePanel.vue'

const props = defineProps({
  question: {
    type: Object,
    default: null
  },
  isOpen: {
    type: Boolean,
    default: false
  },
  mode: {
    type: String,
    default: 'review'
  },
  currentId: {
    type: Number,
    default: null
  },
  currentQuestionUid: {
    type: String,
    default: ''
  },
  currentYear: {
    type: Number,
    default: null
  },
  idList: {
    type: Array,
    default: () => []
  },
  selectedOption: {
    type: String,
    default: ''
  },
  subjectiveDraft: {
    type: String,
    default: ''
  },
  subjectiveAnswer: {
    type: String,
    default: ''
  },
  submissionMeta: {
    type: Object,
    default: () => null
  },
  submissionSyncState: {
    type: String,
    default: 'idle'
  },
  submissionSyncError: {
    type: String,
    default: ''
  },
  submitted: {
    type: Boolean,
    default: false
  },
  showAnalysis: {
    type: Boolean,
    default: false
  },
  selectedTag: {
    type: String,
    default: 'unanswered'
  },
  isWrongCollected: {
    type: Boolean,
    default: false
  },
  wrongBookSaving: {
    type: Boolean,
    default: false
  },
  wrongBookError: {
    type: String,
    default: ''
  },
  isLoggedIn: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits([
  'close',
  'navigate-id',
  'select-option',
  'update-subjective-draft',
  'submit-answer',
  'toggle-analysis',
  'toggle-wrong',
  'retry-submit',
  'require-login'
])

const practicePanelComponentMap = {
  QuestionDrawerBlankPanel,
  QuestionDrawerChoicePanel,
  QuestionDrawerSubjectivePanel
}

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const {
  localCurrentKey,
  hasPrev,
  nextActionText,
  progressText,
  handlePrev,
  handleNext
} = useQuestionDrawerNav(props, emit)
const {
  SUBJECTIVE_MAX_LENGTH,
  starPop,
  selectedOption,
  isSubmitted,
  showExplanation,
  correctAnswer,
  isCorrect,
  explanationToggleText,
  explanationPanelId,
  submitActionText,
  subjectiveDraftText,
  normalizedSubjectiveAnswer,
  subjectiveCharacterCount,
  hasLatestSubjectiveAnswer,
  subjectiveDraftHint,
  subjectiveSubmissionSummary,
  canResubmitSubjective,
  submitDisabled,
  chooseOption,
  handleSubmit,
  handleSubjectiveInput,
  toggleExplanation
} = useQuestionDrawerState(props, emit, { ensureMarkdownRuntime })

const practicePanelComponent = computed(() => {
  // 题型注册表决定当前抽屉实际渲染哪块作答面板，组件本身不写题型分支细节。
  return practicePanelComponentMap[getQuestionPracticeComponent(props.question?.type)] || QuestionDrawerChoicePanel
})
const practicePanelProps = computed(() => {
  if (questionUsesOptionSelection(props.question?.type)) {
    return {
      options: props.question?.options || [],
      selectedOption: selectedOption.value,
      isSubmitted: isSubmitted.value,
      correctAnswer: correctAnswer.value,
      canSelect: props.isLoggedIn,
      renderMarkdown,
      isCorrect: isCorrect.value
    }
  }

  if (questionUsesFormulaSubmission(props.question?.type)) {
    return {
      isLoggedIn: props.isLoggedIn,
      draftText: subjectiveDraftText.value,
      draftHint: subjectiveDraftHint.value,
      characterCount: subjectiveCharacterCount.value,
      submissionSummary: subjectiveSubmissionSummary.value,
      canResubmit: canResubmitSubjective.value,
      submitDisabled: submitDisabled.value,
      hasLatestAnswer: hasLatestSubjectiveAnswer.value,
      latestAnswer: normalizedSubjectiveAnswer.value,
      renderMarkdown
    }
  }

  if (questionUsesTextSubmission(props.question?.type)) {
    return {
      isLoggedIn: props.isLoggedIn,
      draftText: subjectiveDraftText.value,
      draftHint: subjectiveDraftHint.value,
      characterCount: subjectiveCharacterCount.value,
      maxLength: SUBJECTIVE_MAX_LENGTH,
      submissionSummary: subjectiveSubmissionSummary.value,
      canResubmit: canResubmitSubjective.value,
      submitDisabled: submitDisabled.value,
      hasLatestAnswer: hasLatestSubjectiveAnswer.value,
      latestAnswer: normalizedSubjectiveAnswer.value,
      renderMarkdown
    }
  }

  return {}
})

const practicePanelListeners = computed(() => {
  // 不同题型只暴露自己关心的事件，避免无意义的 listener 全量下发到子组件。
  if (questionUsesOptionSelection(props.question?.type)) {
    return {
      select: chooseOption
    }
  }

  if (questionUsesFormulaSubmission(props.question?.type) || questionUsesTextSubmission(props.question?.type)) {
    return {
      'update-draft': handleSubjectiveInput,
      submit: handleSubmit
    }
  }

  return {}
})
</script>

<template>
  <Transition name="overlay-fade">
    <div v-if="isOpen" class="drawer-mask" @click="emit('close')"></div>
  </Transition>
  <aside class="drawer" :class="{ open: isOpen }">
    <QuestionDrawerHeader
      :question="question"
      :selected-tag="selectedTag"
      :is-wrong-collected="isWrongCollected"
      :wrong-book-saving="wrongBookSaving"
      :wrong-book-error="wrongBookError"
      :star-pop="starPop"
      :is-logged-in="isLoggedIn"
      @close="emit('close')"
      @toggle-wrong="emit('toggle-wrong')"
      @require-login="emit('require-login')"
    />

    <div class="drawer-body" v-if="question">
      <Transition name="question-switch" mode="out-in">
        <section
          :key="`${localCurrentKey}-content`"
          class="question-panel"
        >
          <div class="stem markdown-content" v-html="renderMarkdown(question.stem)"></div>

          <component :is="practicePanelComponent" v-bind="practicePanelProps" v-on="practicePanelListeners" />

          <div v-if="isSubmitted" class="action-row">
            <button
              class="analysis-toggle-btn"
              :aria-expanded="showExplanation"
              :aria-controls="explanationPanelId"
              @click="toggleExplanation"
            >
              <svg v-if="!showExplanation" class="analysis-toggle-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M1.5 12s3.8-6 10.5-6 10.5 6 10.5 6-3.8 6-10.5 6S1.5 12 1.5 12z"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
                <circle cx="12" cy="12" r="3.2" stroke="currentColor" stroke-width="1.8" />
              </svg>
              <svg v-else class="analysis-toggle-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M3 3l18 18"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
                <path
                  d="M10.6 6.3A10.7 10.7 0 0 1 12 6c6.7 0 10.5 6 10.5 6a19.4 19.4 0 0 1-4.4 4.6"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
                <path
                  d="M6.2 7.9A18.6 18.6 0 0 0 1.5 12S5.3 18 12 18c1.1 0 2.1-.2 3-.6"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              </svg>
              {{ explanationToggleText }}
            </button>
          </div>

          <div
            v-if="isSubmitted && ['syncing', 'failed'].includes(submissionSyncState)"
            class="submission-sync-tip"
            :class="`state-${submissionSyncState}`"
            role="status"
          >
            <span v-if="submissionSyncState === 'syncing'">正在保存答案...</span>
            <span v-else>{{ submissionSyncError || '答案同步失败，请稍后重试' }}</span>
            <button
              v-if="submissionSyncState === 'failed'"
              type="button"
              class="submission-sync-retry"
              @click="emit('retry-submit')"
            >
              重试
            </button>
          </div>

          <div v-if="isSubmitted && showExplanation" :id="explanationPanelId" class="analysis">
            <h3>解析</h3>
            <div class="markdown-content" v-html="renderMarkdown(question.analysis)"></div>
          </div>

          <div v-if="!isLoggedIn" class="guest-lock-card">
            <div class="guest-lock-copy">
              <strong>登录后可开始作答</strong>
              <p>登录后继续作答</p>
            </div>
            <button class="guest-login-btn" @click="emit('require-login')">立即登录</button>
          </div>
        </section>
      </Transition>

      <QuestionDrawerBottomBar
        :has-prev="hasPrev"
        :progress-text="progressText"
        :is-submitted="isSubmitted"
        :is-submit-disabled="submitDisabled"
        :next-action-text="nextActionText"
        :submit-text="submitActionText"
        @prev="handlePrev"
        @submit="handleSubmit"
        @next="handleNext"
      />
    </div>

    <div class="drawer-body empty" v-else>请选择题目。</div>
  </aside>
</template>

<style scoped>
.drawer-mask {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  backdrop-filter: blur(2px);
  z-index: 55;
}

.drawer {
  --drawer-body-padding: 2rem;
  --drawer-bottom-bar-height: 80px;
  position: fixed;
  top: 0;
  right: 0;
  width: 100vw;
  height: 100vh;
  background: #ffffff;
  border-left: 1px solid var(--learn-line-soft);
  transform: translateX(100%);
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 60;
  display: flex;
  flex-direction: column;
  box-shadow: -8px 0 32px rgba(0, 0, 0, 0.08);
}

.drawer.open {
  transform: translateX(0);
}

.drawer-body {
  flex: 1;
  padding: var(--drawer-body-padding);
  overflow: auto;
  padding-bottom: calc(var(--drawer-bottom-bar-height) + 1rem);
}

.question-panel {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.stem {
  margin: 0 0 1.5rem;
  color: var(--learn-text-strong);
  line-height: 1.6;
  font-size: 1.0625rem;
  font-weight: 600;
}

.action-row {
  display: flex;
  justify-content: center;
  margin: 1.5rem 0;
}

.analysis-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  border: 1px solid #bbf7d0;
  background: #f0fdf4;
  color: #166534;
  border-radius: 999px;
  padding: 0.625rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
}

.analysis-toggle-btn:hover {
  background: #bbf7d0;
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(22, 101, 52, 0.1);
}

.analysis-toggle-icon {
  width: 1.125rem;
  height: 1.125rem;
}

.analysis {
  margin-top: 1rem;
  padding: 1.5rem;
  background: var(--learn-bg-muted, #f8fafc);
  border-radius: 16px;
  border-left: 4px solid #3b82f6;
}

.analysis h3 {
  margin: 0 0 1rem;
  font-size: 1.125rem;
  font-weight: 700;
  color: var(--learn-text-strong);
}

.submission-sync-tip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.875rem 1.25rem;
  border-radius: 12px;
  font-size: 0.875rem;
  font-weight: 500;
  margin-bottom: 1rem;
}

.submission-sync-tip.state-syncing {
  background: #f1f5f9;
  color: #475569;
}

.submission-sync-tip.state-failed {
  background: #fef2f2;
  color: #991b1b;
  border-color: #fecaca;
  border: 1px solid #fecaca;
}

.submission-sync-retry {
  padding: 0.375rem 0.875rem;
  border-radius: 6px;
  border: 1px solid currentColor;
  background: transparent;
  color: inherit;
  font-size: 0.75rem;
  font-weight: 600;
  cursor: pointer;
}

.submission-sync-retry:hover {
  background: rgba(0, 0, 0, 0.05);
}

.guest-lock-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  margin-top: 1.5rem;
  background: #eff6ff;
  border: 1px dashed #bfdbfe;
  border-radius: 16px;
}

.guest-lock-copy strong {
  display: block;
  font-size: 1.125rem;
  font-weight: 700;
  color: #1d4ed8;
  margin-bottom: 0.25rem;
}

.guest-lock-copy p {
  margin: 0;
  font-size: 0.875rem;
  color: #3b82f6;
}

.guest-login-btn {
  padding: 0.625rem 1.5rem;
  background: #2563eb;
  color: #ffffff;
  border: none;
  border-radius: 999px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.2);
}

.guest-login-btn:hover {
  background: #1d4ed8;
  transform: translateY(-1px);
}

/* Markdown Rules */
.markdown-content :deep(p) { margin: 0 0 0.875rem; color: var(--learn-text-body); line-height: 1.6; font-size: 0.9375rem; }
.markdown-content :deep(p:last-child) { margin-bottom: 0; }
.markdown-content :deep(pre) {
  margin: 1rem 0;
  padding: 1rem;
  background: #f8fafc;
  border: 1px solid var(--learn-line-soft);
  border-radius: 12px;
  overflow-x: auto;
}
.markdown-content :deep(code:not(pre code)) {
  background: #f1f5f9;
  color: #334155;
  padding: 0.125rem 0.375rem;
  border-radius: 6px;
  font-size: 0.875em;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
.markdown-content :deep(img) {
  max-width: 100%;
  height: auto;
  border-radius: 8px;
  border: 1px solid var(--learn-line-soft);
  margin: 1rem auto;
  display: block;
}
.markdown-content :deep(.markdown-table-wrap) { overflow-x: auto; margin: 1rem 0; }
.markdown-content :deep(.markdown-table) {
  width: 100%;
  border-collapse: collapse;
  border: 1px solid var(--learn-line-soft);
}
.markdown-content :deep(.markdown-table th),
.markdown-content :deep(.markdown-table td) {
  padding: 0.75rem 1rem;
  border: 1px solid var(--learn-line-soft);
  text-align: left;
}
.markdown-content :deep(.markdown-table th) { background: #f8fafc; font-weight: 600; }

.empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: var(--learn-text-muted);
  font-size: 1rem;
}

.overlay-fade-enter-active,
.overlay-fade-leave-active {
  transition: opacity 0.3s ease;
}
.overlay-fade-enter-from,
.overlay-fade-leave-to {
  opacity: 0;
}

.question-switch-enter-active,
.question-switch-leave-active {
  transition: opacity 0.3s ease, transform 0.3s ease;
}
.question-switch-enter-from {
  opacity: 0;
  transform: translateX(10px);
}
.question-switch-leave-to {
  opacity: 0;
  transform: translateX(-10px);
}

@media (min-width: 1000px) {
  .drawer {
    width: min(600px, 50vw);
  }
}

@media (max-width: 640px) {
  .drawer-body { padding: 1.25rem; }
  .guest-lock-card {
    flex-direction: column;
    align-items: flex-start;
    gap: 1rem;
  }
  .analysis { padding: 1.25rem; }
}

@media (min-width: 1201px) {
  .drawer {
    width: 45vw;
  }
}
</style>
