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
const candidates = computed(() => Array.isArray(payload.value.candidates) ? payload.value.candidates : [])
const sourceExplanation = computed(() => {
  const value = payload.value.source_explanation
  return value && typeof value === 'object' ? value : null
})
const sourceFocus = computed(() => {
  const focus = sourceExplanation.value?.review_focus
  if (!focus || typeof focus !== 'object') return ''
  return focus.point_name || focus.title || ''
})
const sourceBreakdownRows = computed(() => {
  const breakdown = sourceExplanation.value?.source_breakdown
  if (!breakdown || typeof breakdown !== 'object') return []
  return Object.entries(breakdown)
    .filter(([source]) => source)
    .map(([source, count]) => ({ source, count: Number(count || 0) }))
})
const hasSourceExplanation = computed(() => Boolean(sourceExplanation.value?.explanation) || sourceBreakdownRows.value.length > 0)
const isCompleted = computed(() => String(props.card?.state || '') === 'completed')
const actionMap = computed(() => {
  const actions = Array.isArray(props.card?.actions) ? props.card.actions : []
  return actions.reduce((map, action) => {
    if (action?.action_id) map.set(action.action_id, action)
    return map
  }, new Map())
})

function candidateBusyKey(actionId, candidate) {
  return `${actionId}:${candidate?.candidate_id || ''}`
}

function candidateMeta(candidate) {
  if (candidate?.is_group || String(candidate?.kind || '') === 'review_group') {
    const metrics = candidate?.metrics || {}
    const childCount = Number(metrics.child_count || candidate?.child_candidate_ids?.length || 0)
    const questionCount = Array.isArray(candidate?.question_uids) ? candidate.question_uids.length : Number(metrics.question_count || 0)
    const pointName = candidate?.point_name || candidate?.primary_point_id || ''
    const sources = candidate?.source_breakdown && typeof candidate.source_breakdown === 'object'
      ? Object.keys(candidate.source_breakdown).length
      : 0
    const sourceText = sources ? `${sources} 类来源` : ''
    const childText = childCount ? `${childCount} 条建议` : '聚合建议'
    const questionText = questionCount ? `${questionCount} 道错题` : ''
    return [pointName, childText, questionText, sourceText].filter(Boolean).join(' / ')
  }
  if (String(candidate?.kind || '') === 'load_reduction') {
    const count = Array.isArray(candidate?.affected_task_ids) ? candidate.affected_task_ids.length : 0
    const minutes = Number(candidate?.estimated_minutes_delta || 0)
    const countText = count ? `跳过 ${count} 项任务` : '减负建议'
    const minuteText = minutes > 0 ? `减少 ${minutes} 分钟` : ''
    const titles = Array.isArray(candidate?.affected_task_titles) && candidate.affected_task_titles.length
      ? candidate.affected_task_titles.slice(0, 2).join(' · ')
      : ''
    return [countText, minuteText, titles].filter(Boolean).join(' / ')
  }
  const dateText = candidate?.target_date ? `目标 ${candidate.target_date}` : '待确认日期'
  const count = Array.isArray(candidate?.question_uids) ? candidate.question_uids.length : 0
  const countText = count ? `${count} 道错题` : '错题复习'
  const points = Array.isArray(candidate?.point_ids) && candidate.point_ids.length
    ? candidate.point_ids.slice(0, 3).join(' · ')
    : ''
  return [dateText, countText, points].filter(Boolean).join(' / ')
}

function candidateActionLabel(candidate) {
  return candidate?.primary_action_label || actionMap.value.get('adopt_plan_candidate')?.label || '加入计划'
}

async function runCandidateAction(actionId, candidate) {
  if (!props.submitAction || busyAction.value || isCompleted.value) return
  const candidateId = String(candidate?.candidate_id || '').trim()
  if (!candidateId) return
  busyAction.value = candidateBusyKey(actionId, candidate)
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId,
      payload: { candidate_id: candidateId }
    })
  } catch (error) {
    errorText.value = error?.message || '操作失败，请稍后重试'
  } finally {
    busyAction.value = ''
  }
}
</script>

<template>
  <article class="plan-adjustment-card" :data-state="card.state">
    <header class="card-head">
      <div>
        <p class="card-kicker">Plan suggestions</p>
        <h3>待确认计划建议</h3>
      </div>
      <span class="count-badge">{{ Number(payload.pending_count || candidates.length || 0) }} 项</span>
    </header>

    <section v-if="hasSourceExplanation" class="source-block">
      <div class="source-head">
        <h4>为什么有这条建议</h4>
        <span v-if="sourceFocus">{{ sourceFocus }}</span>
      </div>
      <p v-if="sourceExplanation?.explanation" class="source-copy">{{ sourceExplanation.explanation }}</p>
      <div v-if="sourceBreakdownRows.length" class="source-chip-list">
        <span v-for="row in sourceBreakdownRows" :key="row.source" class="source-chip">
          {{ row.source }} × {{ row.count }}
        </span>
      </div>
    </section>

    <div v-if="candidates.length" class="candidate-list">
      <section
        v-for="candidate in candidates"
        :key="candidate.candidate_id || candidate.title"
        class="candidate-row"
      >
        <div class="candidate-copy">
          <strong>{{ candidate.title || '复习本次错题' }}</strong>
          <span>{{ candidate.explanation || candidate.next_suggestion || candidateMeta(candidate) }}</span>
          <small>{{ candidateMeta(candidate) }}</small>
        </div>
        <div class="candidate-actions">
          <button
            v-if="actionMap.get('adopt_plan_candidate')"
            type="button"
            class="primary-btn"
            :disabled="Boolean(busyAction)"
            @click="runCandidateAction('adopt_plan_candidate', candidate)"
          >
            {{ busyAction === candidateBusyKey('adopt_plan_candidate', candidate) ? '处理中...' : candidateActionLabel(candidate) }}
          </button>
          <button
            v-if="actionMap.get('dismiss_plan_candidate')"
            type="button"
            class="ghost-btn"
            :disabled="Boolean(busyAction)"
            @click="runCandidateAction('dismiss_plan_candidate', candidate)"
          >
            {{ busyAction === candidateBusyKey('dismiss_plan_candidate', candidate) ? '处理中...' : (actionMap.get('dismiss_plan_candidate')?.label || '忽略') }}
          </button>
        </div>
      </section>
    </div>

    <p v-else class="empty-copy">暂无待确认计划建议。</p>
    <p v-if="errorText" class="error-copy">{{ errorText }}</p>
  </article>
</template>

<style scoped>
.plan-adjustment-card {
  display: grid;
  gap: 0.85rem;
  padding: 0.95rem;
  border: 1px solid color-mix(in srgb, var(--agent-plan) 18%, var(--agent-line));
  border-left: 3px solid var(--agent-plan);
  border-radius: var(--agent-radius-md);
  background: var(--agent-white);
  color: var(--agent-ink);
  box-shadow: var(--agent-shadow-card);
}

.card-head {
  display: flex;
  justify-content: space-between;
  gap: 0.7rem;
  align-items: flex-start;
}

.source-block {
  display: grid;
  gap: 0.4rem;
  padding: 0.65rem 0.7rem;
  border-radius: var(--agent-radius-sm);
  background: var(--agent-plan-bg);
}

.source-head {
  display: flex;
  justify-content: space-between;
  gap: 0.55rem;
  align-items: center;
}

.source-head h4 {
  margin: 0;
  color: var(--agent-plan);
  font-size: 0.78rem;
  line-height: 1.35;
}

.source-head span {
  color: var(--agent-plan);
  font-size: 0.76rem;
  font-weight: 800;
}

.source-copy {
  margin: 0;
  color: var(--agent-ink-2);
  font-size: 0.8rem;
  line-height: 1.55;
}

.source-chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}

.source-chip {
  display: inline-flex;
  align-items: center;
  min-height: 1.45rem;
  padding: 0 0.45rem;
  border-radius: var(--agent-radius-sm);
  background: var(--agent-white);
  color: var(--agent-ink-3);
  font-size: 0.72rem;
  font-weight: 700;
  overflow-wrap: anywhere;
}

.card-kicker {
  margin: 0;
  color: var(--agent-plan);
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.card-head h3 {
  margin: 0.1rem 0 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.02rem;
  line-height: 1.35;
}

.count-badge {
  display: inline-flex;
  align-items: center;
  min-height: 1.75rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
  font-size: 0.8rem;
  font-weight: 800;
  white-space: nowrap;
}

.candidate-list {
  display: grid;
  gap: 0.45rem;
}

.candidate-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 0.65rem;
  align-items: center;
  padding: 0.65rem 0;
  border-top: 1px solid var(--agent-line);
}

.candidate-row:first-child {
  border-top: 0;
}

.candidate-copy {
  display: grid;
  gap: 0.18rem;
  min-width: 0;
}

.candidate-copy strong,
.candidate-copy span,
.candidate-copy small {
  overflow-wrap: anywhere;
  line-height: 1.45;
}

.candidate-copy strong {
  color: var(--agent-ink);
  font-size: 0.88rem;
}

.candidate-copy span {
  color: var(--agent-ink-2);
  font-size: 0.82rem;
}

.candidate-copy small,
.empty-copy {
  color: var(--agent-ink-3);
  font-size: 0.78rem;
}

.empty-copy,
.error-copy {
  margin: 0;
  line-height: 1.55;
}

.candidate-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  justify-content: flex-end;
}

.primary-btn,
.ghost-btn {
  min-height: 2.15rem;
  padding: 0 0.75rem;
  border-radius: var(--agent-radius-sm);
  font-size: 0.82rem;
  font-weight: 800;
  cursor: pointer;
}

.primary-btn {
  border: 1px solid color-mix(in srgb, var(--agent-plan) 28%, var(--agent-line));
  background: var(--agent-plan);
  color: #ffffff;
}

.ghost-btn {
  border: 1px solid var(--agent-line);
  background: var(--agent-white);
  color: var(--agent-ink-2);
}

.primary-btn:disabled,
.ghost-btn:disabled {
  cursor: wait;
  opacity: 0.65;
}

.error-copy {
  color: var(--agent-alert);
  font-size: 0.84rem;
}

@media (max-width: 720px) {
  .candidate-row {
    grid-template-columns: 1fr;
  }

  .candidate-actions {
    justify-content: flex-start;
  }
}
</style>
