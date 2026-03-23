<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import ExamAnswerCard from './ExamAnswerCard.vue'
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
        <button type="button" class="back-link" @click="emit('back')">返回模拟考试首页</button>
        <h2>{{ session.year }} 年整卷模拟</h2>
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
              <span class="meta-chip">{{ currentQuestion.type === 'subjective' ? '主观题' : '选择题' }}</span>
            </div>
            <p v-if="saveErrorText || saveMessage" class="save-status" :class="{ error: saveErrorText }">
              {{ saveErrorText || saveMessage }}
            </p>
          </div>
        </header>

        <div class="exam-question-scroll">
          <article class="exam-stem markdown-content" v-html="renderMarkdown(currentQuestion.stem)"></article>

          <section v-if="currentQuestion.type === 'choice'" class="exam-option-grid">
            <button
              v-for="option in currentQuestion.options"
              :key="option.key"
              type="button"
              class="exam-option-btn"
              :class="{ active: currentAnswer.selectedOption === option.key }"
              @click="emit('select-option', currentQuestion.questionUid, option.key)"
            >
              <span class="option-key">{{ option.key }}</span>
              <span class="option-text markdown-content" v-html="renderMarkdown(option.text)"></span>
            </button>
          </section>

          <section v-else class="exam-subjective-panel">
            <div v-if="currentQuestion.subQuestions?.length" class="exam-sub-question-list">
              <article v-for="item in currentQuestion.subQuestions" :key="item.id" class="exam-sub-question">
                <h4>小问 {{ item.id }}</h4>
                <p>{{ item.stem }}</p>
              </article>
            </div>

            <textarea
              class="exam-subjective-input"
              :value="currentAnswer.subjectiveAnswer"
              maxlength="5000"
              placeholder="按正式考试的节奏写下推导过程和关键结论。"
              @input="emit('update-subjective-answer', currentQuestion.questionUid, $event.target.value)"
            ></textarea>
          </section>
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
  padding: 1rem 1.15rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.exam-head-copy h2 {
  margin: 0.18rem 0 0;
  color: #0f172a;
  font-size: 1.22rem;
}

.exam-head-copy p {
  margin: 0.38rem 0 0;
  color: #475569;
  line-height: 1.68;
  font-size: 0.9rem;
}

.back-link {
  border: none;
  background: transparent;
  color: #2563eb;
  cursor: pointer;
  padding: 0;
  font-size: 0.82rem;
  font-weight: 700;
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

.exam-option-grid {
  display: grid;
  gap: 0.9rem;
  margin-top: 1.2rem;
}

.exam-option-btn {
  width: 100%;
  border: 1px solid rgba(226, 232, 240, 0.96);
  border-radius: 20px;
  background: #ffffff;
  padding: 1rem 1.02rem;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 0.9rem;
  align-items: flex-start;
  text-align: left;
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.04);
}

.exam-option-btn:hover {
  border-color: rgba(59, 130, 246, 0.3);
  background: #f8fbff;
  transform: translateY(-1px);
}

.exam-option-btn.active {
  border-color: #2563eb;
  background: #eff6ff;
  box-shadow: 0 16px 34px rgba(37, 99, 235, 0.12);
}

.option-key {
  width: 2.2rem;
  height: 2.2rem;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  display: inline-grid;
  place-items: center;
  font-weight: 800;
}

.exam-option-btn.active .option-key {
  background: #2563eb;
  color: #ffffff;
}

.option-text {
  color: #334155;
  font-size: 1rem;
  line-height: 1.82;
}

.exam-subjective-panel {
  display: grid;
  gap: 0.8rem;
  margin-top: 1.2rem;
}

.exam-sub-question-list {
  display: grid;
  gap: 0.6rem;
}

.exam-sub-question {
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #f8fafc;
  padding: 0.8rem 0.9rem;
}

.exam-sub-question h4 {
  margin: 0 0 0.3rem;
  color: #0f172a;
  font-size: 0.88rem;
}

.exam-sub-question p {
  margin: 0;
  color: #475569;
  line-height: 1.65;
}

.exam-subjective-input {
  width: 100%;
  min-height: 240px;
  border: 1px solid #cbd5e1;
  border-radius: 18px;
  background: #f8fafc;
  padding: 0.95rem 1rem;
  resize: vertical;
  font-size: 1rem;
  line-height: 1.82;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, background-color 0.18s ease;
}

.exam-subjective-input:focus {
  outline: none;
  background: #ffffff;
  border-color: #3b82f6;
  box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.12);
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
