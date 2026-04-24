<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import DialogueStructureSync from './_shared/DialogueStructureSync.vue'

const SUBJECTS = ['DS', 'CO', 'OS', 'CN']
const SUBJECT_LABEL = {
  DS: '数据结构',
  CO: '计算机组成原理',
  OS: '操作系统',
  CN: '计算机网络'
}
const LEVELS = ['none', 'basic', 'intermediate', 'advanced']
const LEVEL_LABEL = {
  none: '没学过',
  basic: '基础',
  intermediate: '中等',
  advanced: '熟练'
}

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

const form = reactive(
  Object.fromEntries(SUBJECTS.map((section) => [section, { level: '', notes: '', inferred: false }]))
)
const submitting = ref(false)
const awaitingUpdate = ref(false)
const errorText = ref('')
const fallbackCompleted = ref(false)
const fallbackNotice = ref('')
let fallbackTimer = 0

const displayState = computed(() => {
  if (props.card?.state === 'completed' || fallbackCompleted.value) {
    return 'completed'
  }
  return 'active'
})
const isCompleted = computed(() => displayState.value === 'completed')
const isBusy = computed(() => submitting.value || awaitingUpdate.value)
const actionLabel = computed(() => {
  const submitAction = props.card?.actions?.find((action) => action?.action_id === 'submit')
  return submitAction?.label || '提交自评'
})
const isFormValid = computed(() => SUBJECTS.every((section) => LEVELS.includes(form[section].level)))
const submittedAtText = computed(() => String(props.card?.payload?.submitted_at || ''))

function clearFallbackTimer() {
  if (!fallbackTimer) return
  window.clearTimeout(fallbackTimer)
  fallbackTimer = 0
}

function syncFormFromCard() {
  const entries = props.card?.payload?.entries || {}
  SUBJECTS.forEach((section) => {
    const entry = entries?.[section] || {}
    form[section].level = String(entry?.level || '')
    form[section].notes = String(entry?.notes || '')
    form[section].inferred = isInferredEntry(entry)
  })
}

function isInferredEntry(entry) {
  return Boolean(
    entry?.inferred ||
    entry?.inferred_by_agent ||
    entry?.agent_inferred ||
    entry?.source === 'agent' ||
    entry?.origin === 'agent_inferred'
  )
}

function clearInferred(section) {
  if (!form[section]) return
  form[section].inferred = false
}

function buildSubmitPayload() {
  return {
    entries: Object.fromEntries(
      SUBJECTS.map((section) => [
        section,
        {
          level: form[section].level,
          notes: form[section].notes
        }
      ])
    )
  }
}

async function onSubmit() {
  if (!props.submitAction || !isFormValid.value || isBusy.value) return

  clearFallbackTimer()
  submitting.value = true
  awaitingUpdate.value = false
  fallbackCompleted.value = false
  fallbackNotice.value = ''
  errorText.value = ''

  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId: 'submit',
      payload: buildSubmitPayload()
    })
    submitting.value = false
    awaitingUpdate.value = true
    fallbackTimer = window.setTimeout(() => {
      if (props.card?.state !== 'completed') {
        fallbackCompleted.value = true
        fallbackNotice.value = '同步状态时遇到问题，刷新页面可查看完整状态。'
      }
      awaitingUpdate.value = false
    }, 5000)
  } catch (error) {
    submitting.value = false
    awaitingUpdate.value = false
    errorText.value = error?.message || '提交失败，请稍后重试'
  }
}

watch(
  () => props.card?.payload?.entries,
  () => {
    syncFormFromCard()
  },
  { deep: true, immediate: true }
)

watch(
  () => props.card?.state,
  (state) => {
    if (state === 'completed') {
      clearFallbackTimer()
      submitting.value = false
      awaitingUpdate.value = false
      fallbackCompleted.value = false
      fallbackNotice.value = ''
      errorText.value = ''
    }
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  clearFallbackTimer()
})
</script>

<template>
  <article class="assessment-card" :data-state="displayState">
    <header class="card-head">
      <div>
        <p class="card-kicker">Self assessment</p>
        <h3>408 基础自评</h3>
      </div>
      <span v-if="isCompleted" class="success-badge">✓ 已保存</span>
    </header>

    <div class="subject-list">
      <section v-for="section in SUBJECTS" :key="section" class="subject-row">
        <div class="subject-copy">
          <h4>{{ SUBJECT_LABEL[section] }}</h4>
          <p>{{ section }}</p>
          <DialogueStructureSync
            v-if="form[section].inferred"
            class="inferred-chip"
            :disabled="isCompleted || isBusy"
            @clear="clearInferred(section)"
          />
        </div>

        <div class="level-options">
          <label v-for="level in LEVELS" :key="level" class="level-option">
            <input
              v-model="form[section].level"
              type="radio"
              :name="`level-${card.card_id}-${section}`"
              :value="level"
              :disabled="isCompleted || isBusy"
              @change="clearInferred(section)"
            >
            <span>{{ LEVEL_LABEL[level] }}</span>
          </label>
        </div>

        <textarea
          v-model="form[section].notes"
          class="notes-input"
          :disabled="isCompleted || isBusy"
          maxlength="500"
          placeholder="备注（可选）"
          @input="clearInferred(section)"
        />
      </section>
    </div>

    <footer class="card-foot">
      <p v-if="submittedAtText && isCompleted" class="saved-time">{{ submittedAtText }}</p>
      <p v-if="fallbackNotice" class="inline-note">{{ fallbackNotice }}</p>
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
      <button
        v-if="!isCompleted"
        type="button"
        class="primary-btn"
        :disabled="!isFormValid || isBusy"
        @click="onSubmit"
      >
        {{ isBusy ? '提交中...' : actionLabel }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.assessment-card {
  display: grid;
  gap: 0.85rem;
  padding: 0.95rem;
  border: 1px solid rgba(30, 64, 175, 0.16);
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 10px 26px rgba(15, 23, 42, 0.06);
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.card-kicker {
  margin: 0;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0;
  text-transform: uppercase;
  color: #64748b;
}

.card-head h3 {
  margin: 0.1rem 0 0;
  font-size: 1.02rem;
  line-height: 1.35;
  color: #0f172a;
}

.success-badge {
  display: inline-flex;
  align-items: center;
  min-height: 1.75rem;
  padding: 0 0.6rem;
  border-radius: 999px;
  background: #ecfdf5;
  color: #047857;
  border: 1px solid rgba(16, 185, 129, 0.22);
  font-size: 0.8rem;
  font-weight: 700;
  white-space: nowrap;
}

.subject-list {
  display: grid;
  gap: 0.7rem;
}

.subject-row {
  display: grid;
  grid-template-columns: minmax(8rem, 0.55fr) minmax(13rem, 1fr);
  gap: 0.65rem 0.85rem;
  padding: 0.78rem 0;
  border-top: 1px solid rgba(148, 163, 184, 0.18);
}

.subject-row:first-child {
  border-top: 0;
}

.subject-copy h4 {
  margin: 0;
  font-size: 0.92rem;
  line-height: 1.35;
  color: #0f172a;
}

.subject-copy p {
  margin: 0.15rem 0 0;
  color: #64748b;
  font-size: 0.78rem;
  font-weight: 700;
}

.inferred-chip {
  margin-top: 0.45rem;
}

.level-options {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.45rem;
}

.level-option {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.35rem;
  min-height: 2.25rem;
  padding: 0 0.45rem;
  border: 1px solid rgba(148, 163, 184, 0.24);
  border-radius: 8px;
  color: #334155;
  background: #f8fafc;
  font-size: 0.82rem;
  font-weight: 650;
}

.level-option input {
  width: 0.88rem;
  height: 0.88rem;
  margin: 0;
}

.level-option:has(input:checked) {
  border-color: rgba(37, 99, 235, 0.42);
  background: #eff6ff;
  color: #1d4ed8;
}

.notes-input {
  grid-column: 2;
  width: 100%;
  min-height: 4rem;
  resize: vertical;
  border: 1px solid rgba(148, 163, 184, 0.24);
  border-radius: 8px;
  padding: 0.6rem 0.7rem;
  color: #0f172a;
  background: #ffffff;
  font: inherit;
  line-height: 1.45;
}

.level-option:has(input:disabled),
.notes-input:disabled {
  cursor: not-allowed;
  opacity: 0.78;
}

.card-foot {
  display: grid;
  justify-items: start;
  gap: 0.45rem;
}

.primary-btn {
  min-height: 2.5rem;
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

.saved-time,
.inline-note,
.inline-error {
  margin: 0;
  font-size: 0.82rem;
}

.saved-time {
  color: #64748b;
}

.inline-note {
  color: #92400e;
}

.inline-error {
  color: #991b1b;
}

@media (max-width: 720px) {
  .subject-row {
    grid-template-columns: 1fr;
  }

  .notes-input {
    grid-column: 1;
  }

  .level-options {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
