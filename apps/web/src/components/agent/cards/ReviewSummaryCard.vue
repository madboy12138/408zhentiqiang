<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'

const props = defineProps({
  card: {
    type: Object,
    required: true
  }
})

const router = useRouter()
const payload = computed(() => props.card?.payload || {})
const actions = computed(() => Array.isArray(props.card?.actions) ? props.card.actions : [])
const backToHomeAction = computed(() => {
  return actions.value.find((action) => {
    return action?.action_id === 'back_to_home' && action?.handler === 'client'
  }) || null
})
const backToHomeLabel = computed(() => String(backToHomeAction.value?.label || '返回首页'))
const accuracyPercent = computed(() => Math.round(Number(payload.value.accuracy || 0) * 100))
const wrongQuestionUids = computed(() => Array.isArray(payload.value.wrong_question_uids) ? payload.value.wrong_question_uids : [])
const timeSpent = computed(() => {
  const totalSeconds = Math.max(Math.round(Number(payload.value.time_spent_ms || 0) / 1000), 0)
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = String(totalSeconds % 60).padStart(2, '0')
  return `${minutes}:${seconds}`
})

function backToHome() {
  void router.push('/agent')
}
</script>

<template>
  <article class="review-summary-card">
    <header class="card-head">
      <div>
        <p class="card-kicker">Summary</p>
        <h3>{{ payload.plan_task_title || '复习完成' }}</h3>
      </div>
      <span class="score-badge">{{ payload.correct || 0 }}/{{ payload.total || 0 }}</span>
    </header>

    <div class="summary-grid">
      <section>
        <span>{{ accuracyPercent }}%</span>
        <p>正确率</p>
      </section>
      <section>
        <span>{{ timeSpent }}</span>
        <p>用时</p>
      </section>
      <section>
        <span>{{ payload.mastered_added || 0 }}</span>
        <p>新增掌握</p>
      </section>
    </div>

    <div v-if="wrongQuestionUids.length" class="wrong-list">
      <p>本次错题</p>
      <span v-for="uid in wrongQuestionUids" :key="uid">{{ uid }}</span>
    </div>

    <p class="suggestion">{{ payload.new_next_review_summary || payload.next_suggestion || '返回首页查看下一项计划任务。' }}</p>

    <footer class="card-foot">
      <button v-if="backToHomeAction" type="button" class="primary-btn" @click="backToHome">
        {{ backToHomeLabel }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.review-summary-card {
  display: grid;
  gap: 0.9rem;
  padding: 0.95rem;
  border: 1px solid rgba(16, 185, 129, 0.22);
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

.score-badge {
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

.summary-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.55rem;
}

.summary-grid section {
  display: grid;
  gap: 0.16rem;
  padding: 0.75rem 0.8rem;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 8px;
  background: #f8fafc;
}

.summary-grid span {
  color: #0f172a;
  font-size: 1.18rem;
  font-weight: 850;
}

.summary-grid p,
.wrong-list p,
.suggestion {
  margin: 0;
  color: #64748b;
  font-size: 0.84rem;
  line-height: 1.5;
}

.wrong-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  align-items: center;
  padding: 0.7rem 0.75rem;
  border: 1px solid rgba(239, 68, 68, 0.14);
  border-radius: 8px;
  background: #fef2f2;
}

.wrong-list p {
  width: 100%;
  color: #991b1b;
  font-weight: 800;
}

.wrong-list span {
  max-width: 100%;
  padding: 0.18rem 0.42rem;
  border-radius: 999px;
  background: #ffffff;
  color: #991b1b;
  font-size: 0.75rem;
  font-weight: 700;
  overflow-wrap: anywhere;
}

.card-foot {
  display: grid;
  justify-items: start;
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

@media (max-width: 720px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
