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
import QuestionComments from './QuestionComments.vue'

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
  currentUserName: {
    type: String,
    default: ''
  },
  currentUserAvatar: {
    type: String,
    default: ''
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
  activeTab,
  canOpenDiscussion,
  contentPanelId,
  discussionPanelId,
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
  toggleExplanation,
  switchTab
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
      subQuestions: props.question?.subQuestions || [],
      stemText: props.question?.stem || '',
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
      <div v-if="canOpenDiscussion" class="drawer-tabbar" role="tablist" aria-label="题目详情分区">
        <button
          type="button"
          class="drawer-tab learn-btn learn-btn-secondary"
          :class="{ active: activeTab === 'content' }"
          role="tab"
          :aria-selected="activeTab === 'content'"
          :aria-controls="contentPanelId"
          @click="switchTab('content')"
        >
          题目
        </button>
        <button
          type="button"
          class="drawer-tab learn-btn learn-btn-secondary"
          :class="{ active: activeTab === 'discussion' }"
          role="tab"
          :aria-selected="activeTab === 'discussion'"
          :aria-controls="discussionPanelId"
          @click="switchTab('discussion')"
        >
          讨论
        </button>
      </div>

      <Transition name="question-switch" mode="out-in">
        <section
          v-if="activeTab === 'content'"
          :id="contentPanelId"
          :key="`${localCurrentKey}-content`"
          class="question-panel"
          role="tabpanel"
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
            v-if="isSubmitted && ['syncing', 'synced', 'failed'].includes(submissionSyncState)"
            class="submission-sync-tip"
            :class="`state-${submissionSyncState}`"
            role="status"
          >
            <span v-if="submissionSyncState === 'syncing'">答案正在同步到云端...</span>
            <span v-else-if="submissionSyncState === 'synced'">答案已同步</span>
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
              <p>登录后可查看解析、加入错题本和参与讨论。</p>
            </div>
            <button class="guest-login-btn" @click="emit('require-login')">立即登录</button>
          </div>
        </section>

        <section
          v-else
          :id="discussionPanelId"
          :key="`${localCurrentKey}-discussion`"
          class="discussion-panel"
          role="tabpanel"
        >
          <QuestionComments
            class="drawer-comments drawer-comments-tab"
            :exam-code="question.examCode"
            :question-uid="question.questionUid"
            :current-user-name="currentUserName"
            :current-user-avatar="currentUserAvatar"
          />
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

    <div class="drawer-body empty" v-else>选择题目后在这里查看内容。</div>
  </aside>
</template>

<style scoped>
.drawer-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.25);
  z-index: 25;
}

.drawer {
  --drawer-bottom-bar-height: 72px;
  --drawer-comments-clearance: 104px;
  position: fixed;
  top: 0;
  right: 0;
  width: 100vw;
  height: 100vh;
  background:
    radial-gradient(circle at top left, rgba(191, 219, 254, 0.14), transparent 24%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 252, 0.94) 100%);
  border-left: 1px solid var(--learn-line-soft);
  transform: translateX(100%);
  transition: transform var(--motion-duration-slow) var(--motion-ease-emphasized);
  z-index: 35;
  display: flex;
  flex-direction: column;
  box-shadow: -20px 0 48px rgba(15, 23, 42, 0.12);
}

.drawer.open {
  transform: translateX(0);
}

.drawer-body {
  padding: 40px;
  overflow: auto;
  padding-bottom: calc(var(--drawer-bottom-bar-height) + var(--drawer-comments-clearance));
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.46) transparent;
}

.drawer-tabbar {
  position: sticky;
  top: -40px;
  z-index: 4;
  margin: -40px -40px 1rem;
  padding: 0.9rem 40px 0.75rem;
  display: inline-flex;
  gap: 0.45rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 72%, rgba(248, 250, 252, 0.88) 100%);
  border-bottom: none;
  backdrop-filter: blur(16px);
}

.drawer-tab {
  min-height: 2.2rem;
  padding: 0.42rem 0.94rem;
}

.drawer-tab:hover {
  color: var(--learn-primary-strong);
}

.drawer-tab.active {
  color: #ffffff;
  border-color: transparent;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 54%, #1d4ed8 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 12px 22px rgba(37, 99, 235, 0.2);
}

.question-panel {
  display: grid;
  gap: 0.55rem;
}

.discussion-panel {
  min-height: 0;
}

.drawer-comments {
  margin-top: 1rem;
  margin-bottom: calc(var(--drawer-bottom-bar-height) + 0.85rem);
}

.drawer-comments-tab {
  margin-top: 0;
}

.stem {
  margin: 0 0 1rem;
  color: var(--learn-text-strong);
  line-height: 1.6;
  font-size: 1rem;
  font-weight: 600;
}

.action-row {
  display: flex;
  justify-content: center;
  margin: 20px 0;
}

.primary,
.secondary {
  border-radius: 999px;
  padding: 0.5rem 0.92rem;
  font-size: 0.84rem;
  cursor: pointer;
  font-weight: 800;
}

.primary {
  border: 1px solid transparent;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 54%, #1d4ed8 100%);
  color: #fff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 12px 22px rgba(37, 99, 235, 0.2);
}

.primary:disabled {
  border-color: #bfdbfe;
  background: #bfdbfe;
  color: #eff6ff;
  cursor: not-allowed;
}

.secondary {
  border: 1px solid var(--learn-line-muted);
  background: var(--learn-ghost-soft);
  color: var(--learn-text-strong);
  box-shadow: var(--learn-panel-shadow-soft);
}

.analysis-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  border: none;
  background: linear-gradient(180deg, rgba(236, 253, 245, 0.96) 0%, rgba(220, 252, 231, 0.9) 100%);
  color: var(--learn-success-text);
  border-radius: 9999px;
  padding: 0.45rem 0.98rem;
  font-size: 14px;
  font-weight: 600;
  line-height: 1;
  cursor: pointer;
  transition: background-color 0.2s ease, color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
}

.analysis-toggle-btn:hover {
  background: #bbf7d0;
  color: #15803d;
  box-shadow: 0 10px 20px rgba(34, 197, 94, 0.12);
  transform: translateY(-1px);
}

.analysis-toggle-icon {
  width: 14px;
  height: 14px;
}

.analysis {
  position: relative;
  margin-top: 1rem;
  border: 1px solid var(--learn-line-soft);
  border-radius: 18px;
  padding: 0.92rem 0.96rem 0.92rem 1.08rem;
  background: var(--learn-panel-bg-solid);
  box-shadow: var(--learn-panel-shadow-soft);
}

.submission-sync-tip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
  border: 1px solid #dbe3ee;
  border-radius: 8px;
  background: #f8fafc;
  color: #475569;
  padding: 0.58rem 0.72rem;
  font-size: 0.82rem;
}

.submission-sync-tip.state-synced {
  border-color: #bbf7d0;
  background: #f0fdf4;
  color: #15803d;
}

.submission-sync-tip.state-failed {
  border-color: #fecaca;
  background: #fff1f2;
  color: #be123c;
}

.submission-sync-retry {
  border: 1px solid currentColor;
  border-radius: 8px;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font-size: 0.78rem;
  font-weight: 800;
  padding: 0.24rem 0.52rem;
}

.analysis::before {
  content: '';
  position: absolute;
  left: 0.7rem;
  top: 0.9rem;
  bottom: 0.9rem;
  width: 3px;
  border-radius: 999px;
  background: #60a5fa;
}

.analysis p {
  margin: 0.25rem 0;
  color: var(--learn-text-body);
  font-size: 0.88rem;
  line-height: 1.75;
}

.markdown-content :deep(p) {
  margin: 0.25rem 0;
  color: var(--learn-text-body);
  font-size: 0.88rem;
  line-height: 1.72;
}

.markdown-content :deep(pre) {
  margin: 0.45rem 0;
  padding: 0.7rem 0.8rem;
  border: 1px solid #d7e3f4;
  border-radius: 10px;
  background: linear-gradient(180deg, #f8fbff 0%, #f1f5f9 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85);
  overflow-x: auto;
}

.markdown-content :deep(img) {
  display: block;
  max-width: 100%;
  height: auto;
  margin: 0.45rem auto;
  border: 1px solid #dbe3ee;
  border-radius: 8px;
  background: #ffffff;
}

.markdown-content :deep(.markdown-table-wrap) {
  width: 100%;
  overflow-x: auto;
  margin: 0.55rem 0;
  padding-bottom: 0.1rem;
}

.markdown-content :deep(.markdown-table) {
  width: max-content;
  min-width: 100%;
  border-collapse: collapse;
  table-layout: auto;
  background: #ffffff;
  border: 1px solid #dbe3ee;
  border-radius: 8px;
}

.markdown-content :deep(.markdown-table th),
.markdown-content :deep(.markdown-table td) {
  border: 1px solid #dbe3ee;
  padding: 0.45rem 0.6rem;
  font-size: 0.84rem;
  line-height: 1.5;
  color: #334155;
  text-align: center;
  vertical-align: middle;
  white-space: nowrap;
}

.markdown-content :deep(.markdown-table th) {
  font-weight: 700;
  color: #0f172a;
  background: #f8fafc;
}

.markdown-content :deep(pre code) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;
  font-size: 0.8rem;
  color: #1e293b;
  white-space: pre;
}

.markdown-content :deep(code:not(pre code)) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;
  font-size: 0.82em;
  color: #1e3a5f;
  background: #eef4ff;
  border: 1px solid #d6e4ff;
  border-radius: 5px;
  padding: 0.05rem 0.28rem;
}

.analysis h3 {
  margin: 0 0 0.55rem;
  font-size: 0.9rem;
  color: #1d4ed8;
  font-weight: 700;
  line-height: 1.3;
}

.analysis :deep(p),
.analysis :deep(li) {
  line-height: 1.78;
}

.guest-lock-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  margin-top: 1rem;
  padding: 0.85rem 0.9rem;
  border: 1px dashed rgba(191, 219, 254, 0.88);
  border-radius: 18px;
  background: linear-gradient(135deg, rgba(239, 246, 255, 0.96) 0%, rgba(248, 250, 252, 0.94) 100%);
}

.guest-lock-copy {
  display: grid;
  gap: 0.2rem;
}

.guest-lock-copy strong {
  color: var(--learn-primary-strong);
  font-size: 0.9rem;
}

.guest-lock-copy p {
  margin: 0;
  color: var(--learn-text-body);
  font-size: 0.82rem;
  line-height: 1.5;
}

.guest-login-btn {
  flex-shrink: 0;
  border: 1px solid transparent;
  border-radius: 999px;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 54%, #1d4ed8 100%);
  color: #fff;
  font-size: 0.82rem;
  font-weight: 800;
  padding: 0.42rem 0.82rem;
  cursor: pointer;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 12px 22px rgba(37, 99, 235, 0.2);
}

.empty {
  color: #64748b;
  font-size: 0.9rem;
}

.question-switch-enter-active,
.question-switch-leave-active {
  transition:
    opacity var(--motion-duration-slow) var(--motion-ease-emphasized),
    transform var(--motion-duration-slow) var(--motion-ease-emphasized);
}

.question-switch-enter-from {
  opacity: 0;
  transform: translateX(var(--motion-distance-side));
}

.question-switch-leave-to {
  opacity: 0;
  transform: translateX(calc(var(--motion-distance-side) * -1));
}

@media (min-width: 1000px) {
  .drawer {
    width: min(560px, 50vw);
  }
}

@media (max-width: 640px) {
  .drawer {
    --drawer-comments-clearance: 124px;
  }

  .drawer-tabbar {
    width: calc(100% + 80px);
    overflow-x: auto;
  }

  .guest-lock-card {
    flex-direction: column;
    align-items: flex-start;
  }
}

@media (min-width: 1201px) {
  .drawer {
    width: 45vw;
  }
}
</style>
