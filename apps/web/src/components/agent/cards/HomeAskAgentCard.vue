<script setup>
import { computed, ref } from 'vue'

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

const busy = ref(false)
const errorText = ref('')

const payload = computed(() => props.card?.payload || {})
const title = computed(() => String(payload.value.title || '向 Agent 自由提问'))
const hint = computed(() => String(payload.value.hint || '问计划、问掌握度、问考纲，都可以。'))

async function askAgent() {
  if (!props.submitAction || busy.value) return
  busy.value = true
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId: 'ask_agent',
      payload: {}
    })
  } catch (error) {
    errorText.value = error?.message || '打开 Agent 对话失败，请稍后重试'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <article class="home-ask-agent-card">
    <header class="card-head">
      <div>
        <p class="card-kicker">自由提问</p>
        <h3>{{ title }}</h3>
      </div>
    </header>

    <p class="hint">{{ hint }}</p>

    <footer class="card-foot">
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
      <button type="button" class="primary-btn" :disabled="busy || !submitAction" @click="askAgent">
        {{ busy ? '打开中...' : '问 Agent' }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.home-ask-agent-card {
  display: grid;
  gap: 0.75rem;
  padding: 0.95rem;
  border: 1px solid rgba(37, 99, 235, 0.16);
  border-radius: 8px;
  background: #ffffff;
}

.card-head {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
}

.card-kicker {
  margin: 0;
  color: #64748b;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0;
  text-transform: uppercase;
}

.card-head h3 {
  margin: 0.12rem 0 0;
  color: #0f172a;
  font-size: 1.04rem;
  line-height: 1.35;
}

.hint {
  margin: 0;
  color: #475569;
  font-size: 0.9rem;
  line-height: 1.55;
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
</style>
