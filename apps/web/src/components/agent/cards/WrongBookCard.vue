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
const recentAddedCount = computed(() => Number(payload.value.recent_added_count || payload.value.new_count || 0))
const isDismissed = computed(() => props.card?.state === 'dismissed')
const isActive = computed(() => props.card?.state === 'active')
const hasWrongItems = computed(() => totalOpenCount.value > 0)
const hasDueItems = computed(() => dueTodayCount.value > 0)
const hasRecentAdded = computed(() => recentAddedCount.value > 0)

const stateLabel = computed(() => {
  if (isDismissed.value || !hasWrongItems.value) return '已归档'
  if (hasDueItems.value) return '到期'
  return '等待到期'
})

const statusTitle = computed(() => {
  if (hasDueItems.value) return `${dueTodayCount.value} 道今日到期`
  if (hasWrongItems.value) return '今天暂无到期'
  return '暂无错题'
})

const statusText = computed(() => {
  if (hasDueItems.value) return '建议优先完成今日复习。'
  if (hasWrongItems.value) return '错题已归档，等到期后再复习。'
  return '完成练习后，答错题会自动进入这里。'
})

const buttonLabel = computed(() => {
  if (busyAction.value === 'start_review') return '创建中...'
  if (!hasWrongItems.value) return '暂无错题'
  if (!hasDueItems.value) return '暂无到期'
  return '开始复习'
})

const buttonTone = computed(() => (hasDueItems.value ? 'primary' : 'ghost'))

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
  <article class="wrong-book-card" :data-state="card.state" :data-due="hasDueItems">
    <header class="card-head">
      <div class="card-identity">
        <span class="card-icon" aria-hidden="true">❌</span>
        <div>
          <p class="card-kicker">WRONG BOOK</p>
          <h3>错题本 · 复习入口</h3>
        </div>
      </div>
      <span v-if="hasRecentAdded" class="state-badge tone-new">+{{ recentAddedCount }} 新</span>
      <span v-else class="state-badge" :data-tone="hasDueItems ? 'due' : 'quiet'">{{ stateLabel }}</span>
    </header>

    <section class="review-status" :data-tone="hasDueItems ? 'due' : 'quiet'">
      <div>
        <strong>{{ statusTitle }}</strong>
        <p>{{ statusText }}</p>
      </div>
      <span class="status-dot" aria-hidden="true"></span>
    </section>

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
      <span v-if="isActive && hasDueItems">复习会从到期错题中选取，保持当天任务可控。</span>
      <span v-else-if="isActive">当前没有到期错题，仍保留手动入口。</span>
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
        :data-due="hasDueItems"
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
  gap: 0.8rem;
  padding: 1rem;
  border: 1px solid color-mix(in srgb, var(--agent-wrong) 22%, var(--agent-line));
  border-left: 4px solid var(--agent-wrong);
  border-radius: var(--agent-radius-md);
  background:
    linear-gradient(180deg, rgba(234, 243, 222, 0.42) 0%, rgba(255, 255, 255, 0.96) 38%),
    var(--agent-white);
  color: var(--agent-ink);
  box-shadow: var(--agent-shadow-card);
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.card-identity {
  display: flex;
  align-items: center;
  gap: 0.62rem;
  min-width: 0;
}

.card-icon {
  display: inline-grid;
  flex: 0 0 auto;
  place-items: center;
  width: 2rem;
  height: 2rem;
  border-radius: 0.55rem;
  background: var(--agent-wrong);
  color: var(--agent-white);
  font-size: 0.95rem;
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
  font-size: 1.02rem;
  line-height: 1.35;
}

.state-badge {
  display: inline-flex;
  align-items: center;
  flex: 0 0 auto;
  min-height: 1.65rem;
  padding: 0 0.58rem;
  border-radius: 999px;
  background: var(--agent-paper);
  color: var(--agent-ink-3);
  font-size: 0.76rem;
  font-weight: 800;
}

.state-badge[data-tone='due'],
.state-badge.tone-new {
  background: var(--agent-wrong-bg);
  color: var(--agent-wrong);
}

.review-status {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.85rem;
  padding: 0.78rem 0.85rem;
  border: 1px solid color-mix(in srgb, var(--agent-wrong) 22%, var(--agent-line));
  border-radius: var(--agent-radius-sm);
  background: color-mix(in srgb, var(--agent-wrong-bg) 72%, var(--agent-white));
}

.review-status[data-tone='quiet'] {
  border-color: var(--agent-line);
  background: color-mix(in srgb, var(--agent-paper) 72%, var(--agent-white));
}

.review-status strong {
  display: block;
  color: var(--agent-ink);
  font-size: 0.95rem;
  line-height: 1.35;
}

.review-status p {
  margin: 0.18rem 0 0;
  color: var(--agent-ink-3);
  font-size: 0.8rem;
  line-height: 1.45;
}

.status-dot {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 999px;
  background: var(--agent-wrong);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--agent-wrong) 14%, transparent);
}

.review-status[data-tone='quiet'] .status-dot {
  background: var(--agent-ink-4);
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--agent-line) 62%, transparent);
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.55rem;
}

.summary-grid section {
  display: grid;
  gap: 0.16rem;
  padding: 0.68rem 0.78rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: rgba(255, 255, 255, 0.72);
}

.summary-grid span {
  color: var(--agent-wrong);
  font-size: 1.22rem;
  line-height: 1;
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
  padding: 0 1rem;
  border: 1px solid rgba(99, 153, 34, 0.22);
  border-radius: 999px;
  background: var(--agent-wrong);
  color: var(--agent-white);
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
  transition: transform 0.15s ease, opacity 0.15s ease, border-color 0.15s ease;
}

.primary-btn:hover:not(:disabled) {
  transform: translateY(-1px);
}

.primary-btn.tone-ghost {
  border-color: color-mix(in srgb, var(--agent-wrong) 24%, var(--agent-line));
  background: var(--agent-white);
  color: var(--agent-wrong);
}

.primary-btn[data-due='false'] {
  opacity: 0.78;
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
