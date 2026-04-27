<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps({
  card: {
    type: Object,
    required: true
  },
  submitAction: {
    type: Function,
    default: null
  },
  askCurrentCard: {
    type: Function,
    default: null
  }
})

const router = useRouter()
const selected = ref('')
const startedAt = ref(Date.now())
const submitting = ref(false)
const askingAgent = ref(false)
const errorText = ref('')

const payload = computed(() => props.card?.payload || {})
const options = computed(() => Array.isArray(payload.value.options) ? payload.value.options : [])
const isSubmitted = computed(() => props.card?.state === 'submitted')
const askAgentAction = computed(() => {
  const actions = Array.isArray(props.card?.actions) ? props.card.actions : []
  return actions.find((action) => action?.action_id === 'ask_agent') || null
})
const progressLabel = computed(() => `${payload.value.sequence_number || 1}/${payload.value.total_questions || 10}`)
const correct = computed(() => Boolean(payload.value.correct))
const correctAnswer = computed(() => String(payload.value.correct_answer || payload.value.answer || '').trim())
const previousAttempt = computed(() => payload.value.previous_attempt || null)
const mastered = computed(() => Boolean(payload.value.mastered))

function syncSelected() {
  selected.value = String(payload.value.selected || selected.value || '').trim()
}

function optionKey(option) {
  return String(option?.key || '').trim()
}

function optionText(option) {
  return String(option?.text || option?.content || '')
}

function optionTone(option) {
  const key = optionKey(option)
  if (!isSubmitted.value) return ''
  if (key === correctAnswer.value) return 'correct'
  if (key === selected.value && key !== correctAnswer.value) return 'wrong'
  return ''
}

async function submitAnswer() {
  if (!props.submitAction || !selected.value || submitting.value || isSubmitted.value) return
  submitting.value = true
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId: 'submit',
      payload: {
        selected: selected.value,
        time_spent_ms: Math.max(Date.now() - startedAt.value, 0)
      }
    })
  } catch (error) {
    errorText.value = error?.message || '提交失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}

async function askAgent() {
  if (!isSubmitted.value || !askAgentAction.value || askingAgent.value) return
  askingAgent.value = true
  errorText.value = ''
  try {
    if (props.askCurrentCard) {
      await props.askCurrentCard(props.card)
      return
    }
    if (!props.submitAction) return
    const response = await props.submitAction({
      cardId: props.card.card_id,
      actionId: 'ask_agent',
      payload: {}
    })
    const result = response?.result || response?.response_result || {}
    const sourceCardId = String(result?.source_card_id || props.card?.card_id || '').trim()
    const sourceCardType = String(result?.source_card_type || props.card?.card_type || '').trim()
    await router.push({
      name: 'agent',
      query: {
        exam: '408',
        ...(sourceCardId ? { source_card_id: sourceCardId } : {}),
        ...(sourceCardType ? { source_card_type: sourceCardType } : {})
      }
    })
  } catch (error) {
    errorText.value = error?.message || '进入工作台失败，请稍后重试'
  } finally {
    askingAgent.value = false
  }
}

watch(() => props.card?.payload?.selected, syncSelected, { immediate: true })
</script>

<template>
  <article class="review-question-card" :data-state="card.state">
    <header class="card-head">
      <div>
        <p class="card-kicker">Review</p>
        <h3>{{ payload.title || '错题复习' }}</h3>
      </div>
      <span class="progress-badge">{{ progressLabel }}</span>
    </header>

    <div class="question-meta">
      <span>{{ payload.section || '--' }}</span>
      <span>{{ payload.question_uid || '--' }}</span>
      <span v-if="payload.point_ids?.length">{{ payload.point_ids.join(' · ') }}</span>
    </div>

    <section v-if="previousAttempt" class="previous-panel">
      <p class="previous-title">上次错在这里</p>
      <div class="previous-grid">
        <span>答案：{{ previousAttempt.selected || '--' }}</span>
        <span>复习次数：{{ previousAttempt.review_count ?? 0 }}</span>
        <span>提交时间：{{ previousAttempt.submitted_at || '--' }}</span>
      </div>
    </section>

    <p class="stem-text">{{ payload.stem }}</p>

    <div class="option-list">
      <label
        v-for="option in options"
        :key="optionKey(option)"
        class="option-item"
        :data-tone="optionTone(option)"
      >
        <input
          v-model="selected"
          type="radio"
          :name="`review-${card.card_id}`"
          :value="optionKey(option)"
          :disabled="isSubmitted || submitting"
        >
        <span class="option-key">{{ optionKey(option) }}</span>
        <span class="option-text">{{ optionText(option) }}</span>
      </label>
    </div>

    <section v-if="isSubmitted" class="feedback-panel" :data-correct="correct">
      <p class="feedback-title">{{ correct ? '本次答对' : '本次答错' }}</p>
      <p class="feedback-line">你的答案：{{ selected || '--' }} · 正确答案：{{ correctAnswer || '--' }}</p>
      <p v-if="payload.analysis" class="analysis-text">{{ payload.analysis }}</p>
      <p v-if="mastered" class="analysis-text mastered-line">本条已进入掌握状态</p>
    </section>

    <footer class="card-foot">
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
      <button
        v-if="!isSubmitted"
        type="button"
        class="primary-btn"
        :disabled="!submitAction || !selected || submitting"
        @click="submitAnswer"
      >
        {{ submitting ? '提交中...' : '提交答案' }}
      </button>
      <button
        v-if="isSubmitted && askAgentAction"
        type="button"
        class="secondary-btn"
        :disabled="askingAgent"
        @click="askAgent"
      >
        {{ askingAgent ? '打开中...' : '问 Agent' }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.review-question-card {
  display: grid;
  gap: 0.9rem;
  padding: 0.95rem;
  border: 1px solid color-mix(in srgb, var(--agent-wrong) 20%, var(--agent-line));
  border-left: 3px solid var(--agent-wrong);
  border-radius: var(--agent-radius-md);
  background: var(--agent-white);
  color: var(--agent-ink);
  box-shadow: var(--agent-shadow-card);
}

.card-head {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
}

.card-kicker {
  margin: 0;
  color: var(--agent-wrong);
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.card-head h3 {
  margin: 0.12rem 0 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.04rem;
  line-height: 1.35;
}

.progress-badge {
  display: inline-flex;
  align-items: center;
  height: 1.8rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: var(--agent-wrong-bg);
  color: var(--agent-wrong);
  font-size: 0.82rem;
  font-weight: 800;
}

.question-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  color: var(--agent-ink-3);
  font-size: 0.78rem;
  font-weight: 700;
}

.previous-panel {
  display: grid;
  gap: 0.35rem;
  padding: 0.75rem 0.8rem;
  border: 1px solid rgba(239, 159, 39, 0.2);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-warn-bg);
}

.previous-title {
  margin: 0;
  color: var(--agent-warn);
  font-size: 0.82rem;
  font-weight: 800;
}

.previous-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 0.7rem;
  color: var(--agent-ink-2);
  font-size: 0.8rem;
}

.stem-text,
.analysis-text,
.feedback-line {
  margin: 0;
  color: var(--agent-ink-2);
  font-size: 0.9rem;
  line-height: 1.6;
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
  padding: 0.6rem 0.65rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-paper);
  color: var(--agent-ink-2);
  font-size: 0.86rem;
}

.option-item:has(input:checked) {
  border-color: rgba(99, 153, 34, 0.32);
  background: var(--agent-wrong-bg);
}

.option-item[data-tone='correct'] {
  border-color: rgba(29, 158, 117, 0.3);
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.option-item[data-tone='wrong'] {
  border-color: rgba(226, 75, 74, 0.22);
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

.feedback-panel {
  display: grid;
  gap: 0.3rem;
  padding: 0.75rem 0.8rem;
  border: 1px solid rgba(29, 158, 117, 0.24);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-video-bg);
}

.feedback-panel[data-correct='false'] {
  border-color: rgba(226, 75, 74, 0.18);
  background: var(--agent-alert-bg);
}

.feedback-title {
  margin: 0;
  color: var(--agent-ink);
  font-size: 0.92rem;
  font-weight: 800;
}

.mastered-line {
  font-weight: 700;
  color: var(--agent-video);
}

.card-foot {
  display: grid;
  justify-items: start;
  gap: 0.45rem;
}

.primary-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border: 1px solid rgba(99, 153, 34, 0.22);
  border-radius: 999px;
  background: var(--agent-wrong);
  color: var(--agent-white);
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.secondary-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border: 1px solid rgba(29, 158, 117, 0.22);
  border-radius: 999px;
  background: var(--agent-video-bg);
  color: var(--agent-video);
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn:disabled,
.secondary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

.inline-error {
  margin: 0;
  color: var(--agent-alert);
  font-size: 0.82rem;
}

@media (max-width: 720px) {
  .option-list {
    grid-template-columns: 1fr;
  }
}
</style>
