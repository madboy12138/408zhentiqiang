<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { buildLegacyDiagnosticDraftKey, useCardDraft } from '../../../composables/agent/useCardDraft'

const props = defineProps({
  card: {
    type: Object,
    required: true
  },
  submitAction: {
    type: Function,
    default: null
  }
})

const emit = defineEmits(['request-close'])

const SUBJECT_LABEL = {
  DS: '数据结构',
  CO: '计算机组成原理',
  OS: '操作系统',
  CN: '计算机网络'
}

const answers = reactive({})
const startedAt = ref(Date.now())
const submitting = ref(false)
const errorText = ref('')
const currentIndex = ref(0)
const hydrated = ref(false)

const questions = computed(() => Array.isArray(props.card?.payload?.questions) ? props.card.payload.questions : [])
const completedAnswers = computed(() => props.card?.payload?.answers || {})
const isCompleted = computed(() => props.card?.state === 'completed')
const isReady = computed(() => questions.value.length === 8 && questions.value.every((question) => answers[question.question_uid]))
const stats = computed(() => props.card?.payload?.stats || {})
const totalQuestions = computed(() => questions.value.length || Number(stats.value.question_count || 8))
const diagnosticTestId = computed(() => String(props.card?.payload?.diagnostic_test_id || '').trim())
const questionUids = computed(() => questions.value.map((question) => String(question?.question_uid || '').trim()))
const currentQuestion = computed(() => questions.value[currentIndex.value] || null)
const currentQuestionUid = computed(() => String(currentQuestion.value?.question_uid || '').trim())
const currentAnswer = computed(() => answers[currentQuestionUid.value] || '')
const isLastQuestion = computed(() => currentIndex.value >= questions.value.length - 1)
const primaryButtonLabel = computed(() => {
  if (submitting.value) return '提交中...'
  return isLastQuestion.value ? '完成诊断' : '提交·下一题'
})
const cardType = computed(() => String(props.card?.card_type || 'diagnostic_test').trim())
const cardId = computed(() => String(props.card?.card_id || '').trim())
const legacyDraftKey = computed(() => buildLegacyDiagnosticDraftKey(cardId.value, diagnosticTestId.value))
const draftStorage = useCardDraft({
  cardType,
  cardId,
  legacyKeys: computed(() => [legacyDraftKey.value].filter(Boolean))
})
const draftKey = draftStorage.draftKey
const currentCompletedAnswer = computed(() => completedAnswers.value?.[currentQuestionUid.value] || null)
const correctAnswer = computed(() => String(currentCompletedAnswer.value?.correct_answer || '').trim())
const progressItems = computed(() => {
  return questions.value.map((question, index) => {
    const uid = String(question?.question_uid || '').trim()
    const answered = Boolean(answers[uid])
    if (index === currentIndex.value) return 'active'
    if (answered || index < currentIndex.value) return 'answered'
    return 'pending'
  })
})

function clampIndex(value) {
  const maxIndex = Math.max(questions.value.length - 1, 0)
  return Math.min(Math.max(Number(value) || 0, 0), maxIndex)
}

function sameQuestionUids(draftUids) {
  if (!Array.isArray(draftUids) || draftUids.length !== questionUids.value.length) return false
  return draftUids.every((uid, index) => String(uid) === questionUids.value[index])
}

function readDraft() {
  if (isCompleted.value) return null
  try {
    const parsed = draftStorage.readDraft()
    if (!parsed) return null
    if (!sameQuestionUids(parsed?.questionUids)) {
      draftStorage.clearDraft()
      return null
    }
    return parsed
  } catch {
    draftStorage.clearDraft()
    return null
  }
}

function writeDraft() {
  if (isCompleted.value || !questions.value.length || !hydrated.value) return
  const draftAnswers = {}
  for (const question of questions.value) {
    const uid = String(question?.question_uid || '').trim()
    draftAnswers[uid] = answers[uid] || ''
  }
  draftStorage.writeDraft({
    answers: draftAnswers,
    currentIndex: currentIndex.value,
    questionUids: questionUids.value,
    updatedAt: new Date().toISOString()
  })
}

function clearDraft() {
  draftStorage.clearDraft()
}

function hydrateAnswers() {
  hydrated.value = false
  for (const key of Object.keys(answers)) {
    delete answers[key]
  }
  questions.value.forEach((question) => {
    const saved = completedAnswers.value?.[question.question_uid]?.selected
    answers[question.question_uid] = saved || ''
  })

  if (isCompleted.value) {
    clearDraft()
    currentIndex.value = 0
    hydrated.value = true
    return
  }

  const draft = readDraft()
  if (draft?.answers && typeof draft.answers === 'object') {
    questions.value.forEach((question) => {
      const uid = String(question?.question_uid || '').trim()
      answers[uid] = String(draft.answers[uid] || '').trim()
    })
    currentIndex.value = clampIndex(draft.currentIndex)
  } else {
    currentIndex.value = 0
  }
  hydrated.value = true
}

function optionTone(questionUid, optionKey) {
  if (!isCompleted.value) return ''
  const answer = completedAnswers.value?.[questionUid]
  if (!answer) return ''
  if (answer.correct_answer === optionKey) return 'correct'
  if (answer.selected === optionKey && !answer.correct) return 'wrong'
  return ''
}

function optionKey(option) {
  return String(option?.key || '').trim()
}

function optionText(option) {
  return String(option?.text || option?.content || '')
}

function goPrevious() {
  if (currentIndex.value <= 0) return
  currentIndex.value -= 1
  errorText.value = ''
}

function goNext() {
  if (isLastQuestion.value) return
  if (!isCompleted.value && !currentAnswer.value) return
  currentIndex.value += 1
  errorText.value = ''
}

function saveAndClose() {
  writeDraft()
  emit('request-close')
}

async function onSubmit() {
  if (!props.submitAction || !isReady.value || submitting.value) return
  submitting.value = true
  errorText.value = ''
  const elapsed = Math.max(Date.now() - startedAt.value, 0)
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId: 'submit',
      payload: {
        diagnostic_test_id: props.card.payload.diagnostic_test_id,
        answers: questions.value.map((question) => ({
          question_uid: question.question_uid,
          selected: answers[question.question_uid],
          time_spent_ms: elapsed
        }))
      }
    })
    clearDraft()
  } catch (error) {
    errorText.value = error?.message || '提交失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}

async function onPrimaryAction() {
  if (isCompleted.value) return
  if (!currentAnswer.value) return
  if (!isLastQuestion.value) {
    goNext()
    return
  }
  await onSubmit()
}

watch(
  () => [props.card?.card_id, props.card?.payload?.diagnostic_test_id, props.card?.state],
  hydrateAnswers,
  { immediate: true }
)
watch(() => props.card?.payload?.questions, hydrateAnswers, { deep: true })
watch(() => props.card?.payload?.answers, hydrateAnswers, { deep: true })
watch(answers, writeDraft, { deep: true })
watch(currentIndex, writeDraft)
</script>

<template>
  <article class="diagnostic-card" :data-state="card.state">
    <header class="card-head">
      <div>
        <p class="card-kicker">Diagnostic</p>
        <h3>8 题基础诊断</h3>
        <p class="progress-copy">第 {{ currentIndex + 1 }} / {{ totalQuestions }} 题</p>
      </div>
      <span v-if="isCompleted" class="score-badge">答对 {{ stats.correct_count || 0 }}/{{ stats.question_count || 8 }}</span>
      <span v-else class="score-badge pending-score">{{ currentIndex + 1 }}/{{ totalQuestions }}</span>
    </header>

    <div class="progress-rail" aria-hidden="true">
      <span
        v-for="(state, index) in progressItems"
        :key="`${questionUids[index]}-${index}`"
        :data-state="state"
      ></span>
    </div>

    <section v-if="currentQuestion" class="question-item">
      <div class="question-body">
        <div class="question-title">
          <span>{{ currentQuestion.sequence_number || currentIndex + 1 }}</span>
          <div>
            <p>{{ SUBJECT_LABEL[currentQuestion.section] || currentQuestion.section }}</p>
            <h4>{{ currentQuestion.title }}</h4>
          </div>
        </div>
        <p class="stem-text">{{ currentQuestion.stem }}</p>
        <div class="option-list">
          <label
            v-for="option in currentQuestion.options"
            :key="optionKey(option)"
            class="option-item"
            :data-tone="optionTone(currentQuestionUid, optionKey(option))"
          >
            <input
              v-model="answers[currentQuestionUid]"
              type="radio"
              :name="`diagnostic-${card.card_id}-${currentQuestionUid}`"
              :value="optionKey(option)"
              :disabled="isCompleted || submitting"
            >
            <span class="option-key">{{ optionKey(option) }}</span>
            <span class="option-text">{{ optionText(option) }}</span>
          </label>
        </div>
      </div>

      <section v-if="isCompleted && currentCompletedAnswer" class="feedback-panel" :data-correct="currentCompletedAnswer.correct">
        <p class="feedback-title">{{ currentCompletedAnswer.correct ? '回答正确' : '回答错误' }}</p>
        <p class="feedback-line">你的答案：{{ currentCompletedAnswer.selected || '--' }} · 正确答案：{{ correctAnswer || '--' }}</p>
      </section>
    </section>

    <section v-else class="empty-panel">诊断题目暂不可用</section>

    <footer class="card-foot">
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
      <div class="foot-actions">
        <button
          type="button"
          class="secondary-btn"
          :disabled="currentIndex <= 0 || submitting"
          @click="goPrevious"
        >
          上一题
        </button>
        <button
          v-if="!isCompleted"
          type="button"
          class="primary-btn"
          :disabled="!currentAnswer || submitting || (isLastQuestion && !isReady)"
          @click="onPrimaryAction"
        >
          {{ primaryButtonLabel }}
        </button>
        <button
          v-else
          type="button"
          class="primary-btn"
          :disabled="isLastQuestion || submitting"
          @click="goNext"
        >
          下一题
        </button>
        <button
          v-if="!isCompleted"
          type="button"
          class="ghost-btn"
          :disabled="submitting"
          @click="saveAndClose"
        >
          暂存并关闭
        </button>
      </div>
    </footer>
  </article>
</template>

<style scoped>
.diagnostic-card {
  display: grid;
  gap: 0.9rem;
  padding: 0.95rem;
  border: 1px solid color-mix(in srgb, var(--agent-test) 18%, var(--agent-line));
  border-radius: 8px;
  background: var(--agent-white);
  color: var(--agent-ink);
}

.card-head,
.question-title {
  display: flex;
  align-items: flex-start;
  gap: 0.7rem;
}

.card-head {
  justify-content: space-between;
}

.card-kicker {
  margin: 0;
  color: var(--agent-test);
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0;
  text-transform: uppercase;
}

.card-head h3,
.question-title h4 {
  margin: 0.12rem 0 0;
  color: var(--agent-ink);
  line-height: 1.35;
}

.card-head h3 {
  font-size: 1.04rem;
}

.score-badge {
  display: inline-flex;
  align-items: center;
  min-height: 1.8rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: var(--agent-video-bg);
  color: var(--agent-video);
  font-size: 0.82rem;
  font-weight: 800;
}

.pending-score {
  background: var(--agent-test-bg);
  color: var(--agent-test);
}

.progress-copy {
  margin: 0.14rem 0 0;
  color: var(--agent-ink-3);
  font-size: 0.8rem;
  font-weight: 700;
}

.progress-rail {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 0.22rem;
}

.progress-rail span {
  height: 0.18rem;
  border-radius: 999px;
  background: var(--agent-line-2);
}

.progress-rail span[data-state='answered'],
.progress-rail span[data-state='active'] {
  background: var(--agent-test);
}

.progress-rail span[data-state='active'] {
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--agent-test) 14%, transparent);
}

.question-item {
  display: grid;
  gap: 0.75rem;
}

.question-body {
  display: grid;
  gap: 0.72rem;
}

.question-title > span {
  display: inline-grid;
  place-items: center;
  width: 1.7rem;
  height: 1.7rem;
  border-radius: 999px;
  background: var(--agent-test-bg);
  color: var(--agent-test);
  font-size: 0.78rem;
  font-weight: 800;
}

.question-title p {
  margin: 0;
  color: var(--agent-ink-3);
  font-size: 0.78rem;
  font-weight: 700;
}

.question-title h4 {
  font-size: 0.94rem;
}

.stem-text {
  margin: 0;
  color: var(--agent-ink-2);
  font-size: 0.94rem;
  line-height: 1.55;
  white-space: pre-wrap;
}

.option-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.5rem;
}

.option-item {
  display: flex;
  align-items: flex-start;
  gap: 0.45rem;
  min-width: 0;
  padding: 0.62rem 0.68rem;
  border: 1px solid var(--agent-line);
  border-radius: 8px;
  background: var(--agent-paper);
  color: var(--agent-ink-2);
  font-size: 0.84rem;
}

.option-item:has(input:checked) {
  border-color: color-mix(in srgb, var(--agent-test) 36%, var(--agent-line));
  background: var(--agent-test-bg);
}

.option-item[data-tone='correct'] {
  border-color: color-mix(in srgb, var(--agent-video) 32%, var(--agent-line));
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.option-item[data-tone='wrong'] {
  border-color: color-mix(in srgb, var(--agent-alert) 28%, var(--agent-line));
  background: var(--agent-alert-bg);
  color: var(--agent-alert);
}

.option-key {
  font-weight: 800;
}

.option-text {
  min-width: 0;
  overflow-wrap: anywhere;
}

.card-foot {
  display: grid;
  gap: 0.45rem;
}

.foot-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.55rem;
}

.primary-btn,
.secondary-btn,
.ghost-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border-radius: 8px;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn {
  border: 1px solid color-mix(in srgb, var(--agent-test) 28%, var(--agent-line));
  background: var(--agent-ink);
  color: var(--agent-white);
}

.secondary-btn,
.ghost-btn {
  border: 1px solid var(--agent-line);
  background: var(--agent-white);
  color: var(--agent-ink);
}

.ghost-btn {
  margin-left: auto;
  color: var(--agent-ink-3);
}

.primary-btn:disabled,
.secondary-btn:disabled,
.ghost-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

.inline-error {
  margin: 0;
  color: var(--agent-alert);
  font-size: 0.82rem;
}

.feedback-panel,
.empty-panel {
  display: grid;
  gap: 0.3rem;
  padding: 0.72rem 0.78rem;
  border: 1px solid color-mix(in srgb, var(--agent-video) 24%, var(--agent-line));
  border-radius: var(--agent-radius-sm);
  background: var(--agent-video-bg);
}

.feedback-panel[data-correct='false'] {
  border-color: color-mix(in srgb, var(--agent-alert) 22%, var(--agent-line));
  background: var(--agent-alert-bg);
}

.feedback-title,
.feedback-line,
.empty-panel {
  margin: 0;
  color: var(--agent-ink-2);
  font-size: 0.84rem;
  line-height: 1.5;
}

.feedback-title {
  color: var(--agent-ink);
  font-weight: 800;
}

@media (max-width: 720px) {
  .option-list {
    grid-template-columns: 1fr;
  }

  .foot-actions {
    display: grid;
    grid-template-columns: 1fr;
  }

  .ghost-btn {
    margin-left: 0;
  }
}
</style>
