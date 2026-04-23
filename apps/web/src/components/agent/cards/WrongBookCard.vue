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

const busyAction = ref('')
const errorText = ref('')

const payload = computed(() => props.card?.payload || {})
const dueTodayCount = computed(() => Number(payload.value.due_today_count || 0))
const totalOpenCount = computed(() => Number(payload.value.total_open_count || 0))
const isDismissed = computed(() => props.card?.state === 'dismissed')
const isActive = computed(() => props.card?.state === 'active')

const buttonLabel = computed(() => {
  if (busyAction.value === 'start_review') return '创建中...'
  return '开始复习'
})

const buttonTone = computed(() => (dueTodayCount.value > 0 ? 'primary' : 'ghost'))

async function startReview() {
  if (!props.submitAction || busyAction.value || isDismissed.value) return
  busyAction.value = 'start_review'
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId: 'start_review',
      payload: {}
    })
  } catch (error) {
    errorText.value = error?.message || '创建复习线程失败，请稍后重试'
  } finally {
    busyAction.value = ''
  }
}
</script>

<template>
  <article class="wrong-book-card" :data-state="card.state">
    <header class="card-head">
      <div>
        <p class="card-kicker">Review</p>
        <h3>错题本概览</h3>
      </div>
      <span v-if="isDismissed" class="state-badge">已归档</span>
    </header>

    <div class="summary-grid">
      <section>
        <span>{{ dueTodayCount }}</span>
        <p>今日到期</p>
      </section>
      <section>
        <span>{{ totalOpenCount }}</span>
        <p>全部未掌握</p>
      </section>
    </div>

    <p class="summary-line">
      <span v-if="isActive">当前错题本可直接开始复习。</span>
      <span v-else>错题本已收起，仅保留只读信息。</span>
    </p>

    <div v-if="totalOpenCount === 0" class="empty-tip">
      暂无可复习错题
    </div>

    <footer class="card-foot">
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
      <button
        v-if="!isDismissed"
        type="button"
        class="primary-btn"
        :class="`tone-${buttonTone}`"
        :data-due="dueTodayCount > 0"
        :disabled="Boolean(busyAction) || !submitAction"
        @click="startReview"
      >
        {{ buttonLabel }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.wrong-book-card {
  display: grid;
  gap: 0.85rem;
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

.state-badge {
  display: inline-flex;
  align-items: center;
  min-height: 1.8rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: var(--agent-paper);
  color: var(--agent-ink-3);
  font-size: 0.82rem;
  font-weight: 800;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.55rem;
}

.summary-grid section {
  display: grid;
  gap: 0.16rem;
  padding: 0.75rem 0.8rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-wrong-bg);
}

.summary-grid span {
  color: var(--agent-wrong);
  font-size: 1.18rem;
  font-weight: 850;
}

.summary-grid p,
.summary-line,
.empty-tip {
  margin: 0;
  color: var(--agent-ink-3);
  font-size: 0.84rem;
  line-height: 1.5;
}

.empty-tip {
  padding: 0.7rem 0.75rem;
  border: 1px dashed color-mix(in srgb, var(--agent-line) 70%, var(--agent-ink-4));
  border-radius: var(--agent-radius-sm);
  background: var(--agent-paper);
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

.primary-btn.tone-ghost {
  border-color: var(--agent-line);
  background: var(--agent-white);
  color: var(--agent-ink-2);
}

.primary-btn[data-due='false'] {
  opacity: 0.8;
}

.primary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

.inline-error {
  margin: 0;
  color: var(--agent-alert);
  font-size: 0.82rem;
}

@media (max-width: 720px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
