<script setup>
import { computed, ref } from 'vue'
import { postOnboardingSkipToPlan } from '../../../services/agentClient'

const props = defineProps({
  card: {
    type: Object,
    required: true
  }
})

const visible = computed(() => props.card?.state !== 'archived')
const steps = computed(() => Array.isArray(props.card?.payload?.steps) ? props.card.payload.steps : [])

const skipping = ref(false)
const skipError = ref('')

async function skipToPlan() {
  if (skipping.value) return
  skipping.value = true
  skipError.value = ''
  try {
    await postOnboardingSkipToPlan()
  } catch (error) {
    skipError.value = error?.message || '跳过失败，请稍后重试'
  } finally {
    skipping.value = false
  }
}
</script>

<template>
  <article v-if="visible" class="onboarding-card">
    <header class="card-head">
      <p class="card-kicker">Onboarding</p>
      <h3>准备 14 天学习计划</h3>
    </header>
    <ol class="step-list">
      <li v-for="step in steps" :key="step.id" class="step-item" :data-status="step.status">
        <span class="step-dot" />
        <span class="step-label">{{ step.label }}</span>
      </li>
    </ol>
    <footer class="card-foot">
      <button
        type="button"
        class="skip-btn"
        :disabled="skipping"
        @click="skipToPlan"
      >
        {{ skipping ? '生成中…' : '先用模板跳过' }}
      </button>
      <p class="skip-hint">稍后可以补充自评让计划更贴合你</p>
    </footer>
    <p v-if="skipError" class="inline-error">{{ skipError }}</p>
  </article>
</template>

<style scoped>
.onboarding-card {
  display: grid;
  gap: 0.8rem;
  padding: 0.95rem;
  border: 1px solid rgba(37, 99, 235, 0.16);
  border-radius: 8px;
  background: #ffffff;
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
  margin: 0.12rem 0 0;
  font-size: 1rem;
  line-height: 1.35;
  color: #0f172a;
}

.step-list {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.55rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.step-item {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  min-width: 0;
  padding: 0.55rem 0.6rem;
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 8px;
  background: #f8fafc;
  color: #475569;
  font-size: 0.84rem;
  font-weight: 650;
}

.step-dot {
  flex: 0 0 auto;
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 999px;
  background: #cbd5e1;
}

.step-item[data-status='active'] {
  color: #1d4ed8;
  border-color: rgba(37, 99, 235, 0.28);
  background: #eff6ff;
}

.step-item[data-status='active'] .step-dot {
  background: #2563eb;
}

.step-item[data-status='done'] {
  color: #047857;
  background: #ecfdf5;
  border-color: rgba(16, 185, 129, 0.22);
}

.step-item[data-status='done'] .step-dot {
  background: #10b981;
}

.step-label {
  min-width: 0;
  overflow-wrap: anywhere;
}

.card-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem;
  padding-top: 0.25rem;
}

.skip-btn {
  min-height: 2.2rem;
  padding: 0 0.85rem;
  border: 1px solid rgba(148, 163, 184, 0.36);
  border-radius: 8px;
  background: #ffffff;
  color: #334155;
  font-size: 0.84rem;
  font-weight: 700;
  cursor: pointer;
}

.skip-btn:hover:not(:disabled) {
  border-color: rgba(37, 99, 235, 0.32);
  color: #1d4ed8;
}

.skip-btn:disabled {
  opacity: 0.58;
  cursor: progress;
}

.skip-hint {
  margin: 0;
  color: #64748b;
  font-size: 0.78rem;
}

.inline-error {
  margin: 0;
  color: #991b1b;
  font-size: 0.82rem;
}

@media (max-width: 720px) {
  .step-list {
    grid-template-columns: 1fr;
  }
}
</style>
