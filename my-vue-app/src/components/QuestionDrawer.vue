<script setup>
/**
 * QuestionDrawer
 * 题目详情抽屉，负责题干展示、作答、解析与题间导航。
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { useQuestionDrawerNav } from '../composables/useQuestionDrawerNav'
import AnswerFeedbackPanel from './question-drawer/AnswerFeedbackPanel.vue'
import QuestionDrawerBottomBar from './question-drawer/QuestionDrawerBottomBar.vue'
import QuestionDrawerHeader from './question-drawer/QuestionDrawerHeader.vue'
import QuestionOptionsPanel from './question-drawer/QuestionOptionsPanel.vue'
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
    default: '未做'
  },
  isWrongCollected: {
    type: Boolean,
    default: false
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
  'submit-answer',
  'toggle-analysis',
  'apply-tag',
  'toggle-wrong',
  'require-login'
])

const starPop = ref(false)
const selectedOption = ref('')
const isSubmitted = ref(false)
const showExplanation = ref(false)
const masteredToastVisible = ref(false)
const correctAnswer = computed(() => props.question?.answer || '')
const isCorrect = computed(() => selectedOption.value === correctAnswer.value)
const explanationToggleText = computed(() => (showExplanation.value ? '收起解析' : '查看解析'))
const explanationPanelId = computed(() => `question-analysis-${props.question?.questionUid || props.question?.id || 'empty'}`)
const isPracticeMode = computed(() => props.mode === 'practice')
const submitActionText = computed(() => (props.isLoggedIn ? '提交答案' : '登录后作答'))
const activeTab = ref('content')
const canOpenDiscussion = computed(() => props.isLoggedIn && isSubmitted.value)
const contentPanelId = computed(() => `question-tabpanel-content-${props.question?.questionUid || props.question?.id || 'empty'}`)
const discussionPanelId = computed(() => `question-tabpanel-discussion-${props.question?.questionUid || props.question?.id || 'empty'}`)
let masteredToastTimer = null
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
const {
  localCurrentKey,
  hasPrev,
  nextActionText,
  progressText,
  drawerStatusToneClass,
  handlePrev,
  handleNext
} = useQuestionDrawerNav(props, emit)

watch(
  () => props.isWrongCollected,
  (next, prev) => {
    if (!next || prev === next) return
    starPop.value = false
    requestAnimationFrame(() => {
      starPop.value = true
      setTimeout(() => {
        starPop.value = false
      }, 240)
    })
  }
)

function chooseOption(optionKey) {
  if (!props.isLoggedIn || isSubmitted.value) return
  selectedOption.value = optionKey
  emit('select-option', optionKey)
}

function isSubmitDisabled() {
  if (!props.isLoggedIn) return false
  if (!props.question || isSubmitted.value) return true
  if (props.question.type === 'choice') return !selectedOption.value
  return false
}

function handleSubmit() {
  if (!props.isLoggedIn) {
    emit('require-login')
    return
  }
  if (isSubmitDisabled()) return
  isSubmitted.value = true
  showExplanation.value = true
  if (isPracticeMode.value && isCorrect.value) {
    masteredToastVisible.value = true
    if (masteredToastTimer) {
      clearTimeout(masteredToastTimer)
    }
    masteredToastTimer = setTimeout(() => {
      masteredToastVisible.value = false
      masteredToastTimer = null
    }, 2200)
  }
  emit('submit-answer')
}

function toggleExplanation() {
  if (!isSubmitted.value) return
  showExplanation.value = !showExplanation.value
  emit('toggle-analysis')
}

function switchTab(nextTab) {
  if (nextTab === 'discussion' && canOpenDiscussion.value) {
    activeTab.value = 'discussion'
    return
  }
  activeTab.value = 'content'
}

function initializeLocalStateByMode() {
  masteredToastVisible.value = false
  if (masteredToastTimer) {
    clearTimeout(masteredToastTimer)
    masteredToastTimer = null
  }
  if (props.mode === 'practice') {
    selectedOption.value = ''
    isSubmitted.value = false
    showExplanation.value = false
    return
  }
  selectedOption.value = props.selectedOption || ''
  isSubmitted.value = Boolean(props.submitted)
  showExplanation.value = Boolean(props.showAnalysis)
}

onBeforeUnmount(() => {
  if (masteredToastTimer) {
    clearTimeout(masteredToastTimer)
    masteredToastTimer = null
  }
})

watch(
  () => [props.question?.questionUid, props.mode],
  () => {
    if (!props.question) return
    activeTab.value = 'content'
    initializeLocalStateByMode()
  },
  { immediate: true }
)

watch(
  () => props.isOpen,
  (open) => {
    if (!open) return
    activeTab.value = 'content'
    ensureMarkdownRuntime()
  },
  { immediate: true }
)

watch(
  canOpenDiscussion,
  (enabled) => {
    if (enabled) return
    activeTab.value = 'content'
  },
  { immediate: true }
)

watch(
  () => props.selectedOption,
  (next) => {
    if (props.mode === 'practice') return
    selectedOption.value = next || ''
  },
  { immediate: true }
)

watch(
  () => props.showAnalysis,
  (next) => {
    if (props.mode === 'practice') return
    showExplanation.value = Boolean(next)
  },
  { immediate: true }
)

watch(
  () => props.submitted,
  (next, prev) => {
    if (props.mode === 'practice') return
    isSubmitted.value = Boolean(next)
    if (next && !prev) {
      showExplanation.value = true
    }
  },
  { immediate: true }
)
</script>

<template>
  <div v-if="isOpen" class="drawer-mask" @click="emit('close')"></div>
  <aside class="drawer" :class="{ open: isOpen }">
    <QuestionDrawerHeader
      :question="question"
      :selected-tag="selectedTag"
      :is-wrong-collected="isWrongCollected"
      :star-pop="starPop"
      :is-logged-in="isLoggedIn"
      @close="emit('close')"
      @toggle-wrong="emit('toggle-wrong')"
      @apply-tag="(tag) => emit('apply-tag', tag)"
      @require-login="emit('require-login')"
    />

    <div class="drawer-body" v-if="question">
      <div v-if="canOpenDiscussion" class="drawer-tabbar" role="tablist" aria-label="题目详情分区">
        <button
          type="button"
          class="drawer-tab"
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
          class="drawer-tab"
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

          <template v-if="question.type === 'choice'">
            <QuestionOptionsPanel
              :options="question.options"
              :selected-option="selectedOption"
              :is-submitted="isSubmitted"
              :correct-answer="correctAnswer"
              :can-select="isLoggedIn"
              :render-markdown="renderMarkdown"
              @select="chooseOption"
            />

            <AnswerFeedbackPanel
              :is-submitted="isSubmitted"
              :show-explanation="showExplanation"
              :is-correct="isCorrect"
              :selected-option="selectedOption"
              :correct-answer="correctAnswer"
              :is-practice-mode="isPracticeMode"
              :mastered-toast-visible="masteredToastVisible"
              :is-wrong-collected="isWrongCollected"
              @remove-wrong="emit('toggle-wrong')"
            />
          </template>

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

          <div v-if="isSubmitted && showExplanation" :id="explanationPanelId" class="analysis">
            <h3>解析</h3>
            <div class="markdown-content" v-html="renderMarkdown(question.analysis)"></div>
          </div>

          <div v-if="!isLoggedIn" class="guest-lock-card">
            <div class="guest-lock-copy">
              <strong>游客模式仅支持浏览题目内容</strong>
              <p>登录后可作答、查看解析、记录标签、加入错题本，并参与题目讨论。</p>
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
            :question-uid="question.questionUid"
            :question-id="question.id"
            :current-user-name="currentUserName"
            :current-user-avatar="currentUserAvatar"
          />
        </section>
      </Transition>

      <QuestionDrawerBottomBar
        :has-prev="hasPrev"
        :drawer-status-tone-class="drawerStatusToneClass"
        :progress-text="progressText"
        :is-submitted="isSubmitted"
        :is-submit-disabled="isSubmitDisabled()"
        :next-action-text="nextActionText"
        :submit-text="submitActionText"
        @prev="handlePrev"
        @submit="handleSubmit"
        @next="handleNext"
      />
    </div>

    <div class="drawer-body empty" v-else>
      点击左侧任意题目，可在此查看题干；登录后可继续作答、查看解析与记录学习状态。
    </div>
  </aside>
</template>

<style scoped>
.drawer-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.25);
  z-index: 20;
}

.drawer {
  --drawer-bottom-bar-height: 72px;
  --drawer-comments-clearance: 104px;
  position: fixed;
  top: 0;
  right: 0;
  width: 100vw;
  height: 100vh;
  background: #ffffff;
  border-left: 1px solid #e2e8f0;
  transform: translateX(100%);
  transition: transform 0.32s cubic-bezier(0.22, 1, 0.36, 1);
  z-index: 21;
  display: flex;
  flex-direction: column;
}

.drawer.open {
  transform: translateX(0);
}

.drawer-body {
  padding: 40px;
  overflow: auto;
  padding-bottom: calc(var(--drawer-bottom-bar-height) + var(--drawer-comments-clearance));
}

.drawer-tabbar {
  position: sticky;
  top: -40px;
  z-index: 4;
  margin: -40px -40px 1rem;
  padding: 0.9rem 40px 0.75rem;
  display: inline-flex;
  gap: 0.45rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 72%, rgba(255, 255, 255, 0.88) 100%);
  border-bottom: 1px solid #eef2f7;
  backdrop-filter: blur(8px);
}

.drawer-tab {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #475569;
  border-radius: 999px;
  padding: 0.42rem 0.94rem;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.2s ease;
}

.drawer-tab:hover {
  border-color: #bfdbfe;
  background: #eff6ff;
  color: #1d4ed8;
}

.drawer-tab.active {
  border-color: #2563eb;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow: 0 8px 18px rgba(37, 99, 235, 0.22);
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
  color: #1f2937;
  line-height: 1.6;
  font-size: 0.98rem;
  font-weight: 600;
}

.essay-label {
  display: block;
  margin-bottom: 0.5rem;
  font-size: 0.88rem;
  color: #334155;
}

.essay-input {
  width: 100%;
  min-height: 180px;
  border: 1px solid #d1d5db;
  border-radius: 10px;
  padding: 0.7rem;
  resize: vertical;
  font-size: 0.9rem;
}

.action-row {
  display: flex;
  justify-content: center;
  margin: 20px 0;
}

.primary,
.secondary {
  border-radius: 8px;
  padding: 0.4rem 0.75rem;
  font-size: 0.86rem;
  cursor: pointer;
}

.primary {
  border: 1px solid #2563eb;
  background: #2563eb;
  color: #fff;
}

.primary:disabled {
  border-color: #bfdbfe;
  background: #bfdbfe;
  color: #eff6ff;
  cursor: not-allowed;
}

.secondary {
  border: 1px solid #cbd5e1;
  background: #fff;
  color: #0f172a;
}

.analysis-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  border: 1px solid #10b981;
  background: transparent;
  color: #10b981;
  border-radius: 9999px;
  padding: 6px 20px;
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  transition: background-color 0.2s ease, color 0.2s ease, border-color 0.2s ease;
}

.analysis-toggle-btn:hover {
  background: #ecfdf5;
}

.analysis-toggle-icon {
  width: 14px;
  height: 14px;
}

.analysis {
  margin-top: 1rem;
  border: 1px solid #dbeafe;
  border-left: 4px solid #60a5fa;
  border-radius: 10px;
  padding: 0.78rem 0.82rem;
  background: #ffffff;
}

.analysis p {
  margin: 0.25rem 0;
  color: #334155;
  font-size: 0.88rem;
}

.markdown-content :deep(p) {
  margin: 0.25rem 0;
  color: #334155;
  font-size: 0.88rem;
  line-height: 1.65;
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
  margin: 0 0 0.5rem;
  font-size: 0.9rem;
  color: #1d4ed8;
  font-weight: 700;
}

.guest-lock-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  margin-top: 1rem;
  padding: 0.85rem 0.9rem;
  border: 1px dashed #bfdbfe;
  border-radius: 12px;
  background: linear-gradient(135deg, #eff6ff 0%, #f8fafc 100%);
}

.guest-lock-copy {
  display: grid;
  gap: 0.2rem;
}

.guest-lock-copy strong {
  color: #1e3a8a;
  font-size: 0.9rem;
}

.guest-lock-copy p {
  margin: 0;
  color: #475569;
  font-size: 0.82rem;
  line-height: 1.5;
}

.guest-login-btn {
  flex-shrink: 0;
  border: 1px solid #2563eb;
  border-radius: 999px;
  background: #2563eb;
  color: #fff;
  font-size: 0.82rem;
  font-weight: 600;
  padding: 0.42rem 0.82rem;
  cursor: pointer;
}

.sub-qa-list {
  margin-top: 0.55rem;
  display: grid;
  gap: 0.45rem;
}

.sub-qa-item {
  border: 1px solid #d9e2ef;
  border-radius: 8px;
  padding: 0.5rem 0.55rem;
  background: #fff;
}

.sub-qa-item h4 {
  margin: 0 0 0.3rem;
  font-size: 0.84rem;
  color: #0f172a;
}

.sub-qa-item p {
  margin: 0.2rem 0;
  font-size: 0.82rem;
}

.sub-stem {
  color: #334155;
}

.empty {
  color: #64748b;
  font-size: 0.9rem;
}

.question-switch-enter-active,
.question-switch-leave-active {
  transition: all 0.26s cubic-bezier(0.22, 1, 0.36, 1);
}

.question-switch-enter-from {
  opacity: 0;
  transform: translateX(14px);
}

.question-switch-leave-to {
  opacity: 0;
  transform: translateX(-14px);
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
