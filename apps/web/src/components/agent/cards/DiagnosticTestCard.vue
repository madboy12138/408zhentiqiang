<script setup>
import { computed, reactive, ref, watch } from 'vue'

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

const questions = computed(() => Array.isArray(props.card?.payload?.questions) ? props.card.payload.questions : [])
const completedAnswers = computed(() => props.card?.payload?.answers || {})
const isCompleted = computed(() => props.card?.state === 'completed')
const isReady = computed(() => questions.value.length === 8 && questions.value.every((question) => answers[question.question_uid]))
const stats = computed(() => props.card?.payload?.stats || {})

function syncAnswers() {
  questions.value.forEach((question) => {
    const saved = completedAnswers.value?.[question.question_uid]?.selected
    answers[question.question_uid] = saved || answers[question.question_uid] || ''
  })
}

function optionTone(questionUid, optionKey) {
  if (!isCompleted.value) return ''
  const answer = completedAnswers.value?.[questionUid]
  if (!answer) return ''
  if (answer.correct_answer === optionKey) return 'correct'
  if (answer.selected === optionKey && !answer.correct) return 'wrong'
  return ''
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
  } catch (error) {
    errorText.value = error?.message || '提交失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}

watch(() => props.card?.payload?.questions, syncAnswers, { deep: true, immediate: true })
watch(() => props.card?.payload?.answers, syncAnswers, { deep: true })
</script>

<template>
  <article class="diagnostic-card" :data-state="card.state">
    <header class="card-head">
      <div>
        <p class="card-kicker">Diagnostic</p>
        <h3>8 题基础诊断</h3>
      </div>
      <span v-if="isCompleted" class="score-badge">{{ stats.correct_count || 0 }}/{{ stats.question_count || 8 }}</span>
    </header>

    <div class="question-list">
      <section v-for="question in questions" :key="question.question_uid" class="question-item">
        <div class="question-title">
          <span>{{ question.sequence_number }}</span>
          <div>
            <p>{{ SUBJECT_LABEL[question.section] || question.section }}</p>
            <h4>{{ question.title }}</h4>
          </div>
        </div>
        <p class="stem-text">{{ question.stem }}</p>
        <div class="option-list">
          <label
            v-for="option in question.options"
            :key="option.key"
            class="option-item"
            :data-tone="optionTone(question.question_uid, option.key)"
          >
            <input
              v-model="answers[question.question_uid]"
              type="radio"
              :name="`diagnostic-${card.card_id}-${question.question_uid}`"
              :value="option.key"
              :disabled="isCompleted || submitting"
            >
            <span class="option-key">{{ option.key }}</span>
            <span class="option-text">{{ option.text }}</span>
          </label>
        </div>
      </section>
    </div>

    <footer class="card-foot">
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
      <button v-if="!isCompleted" type="button" class="primary-btn" :disabled="!isReady || submitting" @click="onSubmit">
        {{ submitting ? '提交中...' : '提交诊断' }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.diagnostic-card {
  display: grid;
  gap: 0.9rem;
  padding: 0.95rem;
  border: 1px solid rgba(37, 99, 235, 0.16);
  border-radius: 8px;
  background: #ffffff;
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
  color: #64748b;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0;
  text-transform: uppercase;
}

.card-head h3,
.question-title h4 {
  margin: 0.12rem 0 0;
  color: #0f172a;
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
  background: #ecfdf5;
  color: #047857;
  font-size: 0.82rem;
  font-weight: 800;
}

.question-list {
  display: grid;
  gap: 0.85rem;
}

.question-item {
  display: grid;
  gap: 0.58rem;
  padding-top: 0.85rem;
  border-top: 1px solid rgba(148, 163, 184, 0.18);
}

.question-item:first-child {
  padding-top: 0;
  border-top: 0;
}

.question-title > span {
  display: inline-grid;
  place-items: center;
  width: 1.7rem;
  height: 1.7rem;
  border-radius: 999px;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 0.78rem;
  font-weight: 800;
}

.question-title p {
  margin: 0;
  color: #64748b;
  font-size: 0.78rem;
  font-weight: 700;
}

.question-title h4 {
  font-size: 0.94rem;
}

.stem-text {
  margin: 0;
  color: #334155;
  font-size: 0.88rem;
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
  padding: 0.55rem 0.6rem;
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 8px;
  background: #f8fafc;
  color: #334155;
  font-size: 0.84rem;
}

.option-item:has(input:checked) {
  border-color: rgba(37, 99, 235, 0.35);
  background: #eff6ff;
}

.option-item[data-tone='correct'] {
  border-color: rgba(16, 185, 129, 0.3);
  background: #ecfdf5;
  color: #047857;
}

.option-item[data-tone='wrong'] {
  border-color: rgba(239, 68, 68, 0.22);
  background: #fef2f2;
  color: #991b1b;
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
  justify-items: start;
  gap: 0.45rem;
}

.primary-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border: 1px solid rgba(37, 99, 235, 0.2);
  border-radius: 8px;
  background: #2563eb;
  color: #ffffff;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

.inline-error {
  margin: 0;
  color: #991b1b;
  font-size: 0.82rem;
}

@media (max-width: 720px) {
  .option-list {
    grid-template-columns: 1fr;
  }
}
</style>
