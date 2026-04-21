<script setup>
import { computed, ref } from 'vue'
import CardSkeleton from './_shared/CardSkeleton.vue'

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
const tasks = computed(() => Array.isArray(payload.value.tasks) ? payload.value.tasks : [])
const groupedTasks = computed(() => {
  const groups = new Map()
  tasks.value.forEach((task) => {
    const key = task.date || '未定日期'
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(task)
  })
  return Array.from(groups.entries()).map(([date, items]) => ({ date, items }))
})
const isPending = computed(() => props.card?.state === 'pending')
const isCompleted = computed(() => props.card?.state === 'completed')
const hasPlan = computed(() => Boolean(payload.value.plan_id))
const errorMessage = computed(() => payload.value.error?.message || '')

async function runAction(actionId) {
  if (!props.submitAction || busyAction.value) return
  busyAction.value = actionId
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId,
      payload: {}
    })
  } catch (error) {
    errorText.value = error?.message || '操作失败，请稍后重试'
  } finally {
    busyAction.value = ''
  }
}
</script>

<template>
  <CardSkeleton v-if="isPending" />
  <article v-else class="plan-card" :data-state="card.state">
    <header class="card-head">
      <div>
        <p class="card-kicker">Plan</p>
        <h3>14 天学习计划</h3>
      </div>
      <span v-if="isCompleted" class="success-badge">已采纳</span>
    </header>

    <p class="rationale">{{ payload.rationale || '计划已生成。' }}</p>
    <p v-if="errorMessage" class="inline-note">{{ errorMessage }}</p>

    <div v-if="groupedTasks.length" class="task-groups">
      <section v-for="group in groupedTasks" :key="group.date" class="task-day">
        <h4>{{ group.date }}</h4>
        <ul>
          <li v-for="task in group.items" :key="task.id || `${group.date}-${task.title}`">
            <span>{{ task.section }}</span>
            <div>
              <p>{{ task.title }}</p>
              <small>{{ task.task_type }} · {{ task.estimated_minutes }} 分钟</small>
            </div>
          </li>
        </ul>
      </section>
    </div>
    <div v-else class="empty-plan">暂无可采纳任务</div>

    <footer class="card-foot">
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
      <button
        v-if="!isCompleted && hasPlan"
        type="button"
        class="primary-btn"
        :disabled="Boolean(busyAction)"
        @click="runAction('adopt')"
      >
        {{ busyAction === 'adopt' ? '提交中...' : '采纳计划' }}
      </button>
      <button
        v-if="!isCompleted"
        type="button"
        class="secondary-btn"
        :disabled="Boolean(busyAction)"
        @click="runAction('regenerate')"
      >
        {{ busyAction === 'regenerate' ? '生成中...' : '重新生成' }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.plan-card {
  display: grid;
  gap: 0.85rem;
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

.success-badge {
  display: inline-flex;
  align-items: center;
  height: 1.8rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: #ecfdf5;
  color: #047857;
  font-size: 0.82rem;
  font-weight: 800;
}

.rationale,
.inline-note,
.inline-error {
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.5;
}

.rationale {
  color: #334155;
}

.inline-note {
  color: #92400e;
}

.inline-error {
  color: #991b1b;
}

.task-groups {
  display: grid;
  gap: 0.7rem;
}

.task-day {
  display: grid;
  gap: 0.45rem;
  padding-top: 0.65rem;
  border-top: 1px solid rgba(148, 163, 184, 0.18);
}

.task-day h4 {
  margin: 0;
  color: #475569;
  font-size: 0.82rem;
}

.task-day ul {
  display: grid;
  gap: 0.45rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.task-day li {
  display: grid;
  grid-template-columns: 2.4rem minmax(0, 1fr);
  gap: 0.55rem;
  align-items: start;
}

.task-day li > span {
  display: inline-grid;
  place-items: center;
  min-height: 1.65rem;
  border-radius: 8px;
  background: #eff6ff;
  color: #1d4ed8;
  font-size: 0.75rem;
  font-weight: 800;
}

.task-day p {
  margin: 0;
  color: #0f172a;
  font-size: 0.88rem;
  line-height: 1.4;
}

.task-day small {
  color: #64748b;
  font-size: 0.78rem;
}

.empty-plan {
  padding: 0.75rem 0.8rem;
  border: 1px dashed rgba(148, 163, 184, 0.24);
  border-radius: 8px;
  color: #64748b;
  font-size: 0.86rem;
}

.card-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  align-items: center;
}

.primary-btn,
.secondary-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border-radius: 8px;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn {
  border: 1px solid rgba(37, 99, 235, 0.2);
  background: #2563eb;
  color: #ffffff;
}

.secondary-btn {
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: #ffffff;
  color: #334155;
}

.primary-btn:disabled,
.secondary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}
</style>
