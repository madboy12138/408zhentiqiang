<script setup>
import { computed, ref, watch } from 'vue'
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

const reflectionText = ref('')
const busyAction = ref('')
const errorText = ref('')

const payload = computed(() => props.card?.payload || {})
const segments = computed(() => payload.value.segments || {})
const agentSummary = computed(() => payload.value.agent_summary || {})
const nextDaySuggestions = computed(() => Array.isArray(payload.value.next_day_suggestions) ? payload.value.next_day_suggestions : [])
const planCandidates = computed(() => {
  return Array.isArray(payload.value.plan_adjustment_candidates) ? payload.value.plan_adjustment_candidates : []
})
const planSourceExplanation = computed(() => {
  const value = payload.value.plan_adjustment_source_explanation
  return value && typeof value === 'object' ? value : null
})
const planSourceFocus = computed(() => {
  const focus = planSourceExplanation.value?.review_focus
  if (!focus || typeof focus !== 'object') return ''
  return focus.point_name || focus.title || ''
})
const planSourceBreakdownRows = computed(() => {
  const breakdown = planSourceExplanation.value?.source_breakdown
  if (!breakdown || typeof breakdown !== 'object') return []
  return Object.entries(breakdown)
    .filter(([source]) => source)
    .map(([source, count]) => ({ source, count: Number(count || 0) }))
})
const hasPlanSourceExplanation = computed(() => Boolean(planSourceExplanation.value?.explanation) || planSourceBreakdownRows.value.length > 0)
const isPending = computed(() => props.card?.state === 'pending')
const isError = computed(() => Boolean(payload.value.summary_error))
const isCompleted = computed(() => props.card?.state === 'completed')
const hasReflectionAction = computed(() =>
  (Array.isArray(props.card?.actions) ? props.card.actions : []).some((action) => action?.action_id === 'add_reflection')
)
const actionMap = computed(() => {
  const actions = Array.isArray(props.card?.actions) ? props.card.actions : []
  return actions.reduce((map, action) => {
    if (action?.action_id) {
      map.set(action.action_id, action)
    }
    return map
  }, new Map())
})

function syncReflectionText() {
  reflectionText.value = String(payload.value.user_reflection_text || '')
}

function segmentValue(key) {
  return segments.value?.[key] || {}
}

function formatMinutes(value) {
  const minutes = Number(value || 0)
  return `${minutes} 分钟`
}

function formatPercent(value) {
  const ratio = Number(value || 0)
  return `${Math.round(ratio * 100)}%`
}

function planTaskLabel(task) {
  const labels = {
    done: '已完成',
    partial: '部分完成',
    missed: '未完成',
    skipped: '已跳过'
  }
  return labels[String(task?.status || '')] || '未完成'
}

async function runAction(actionId, payload = {}, busyKey = actionId) {
  if (!props.submitAction || busyAction.value || isCompleted.value) return
  busyAction.value = busyKey
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId,
      payload
    })
  } catch (error) {
    errorText.value = error?.message || '操作失败，请稍后重试'
  } finally {
    busyAction.value = ''
  }
}

function candidateBusyKey(actionId, candidate) {
  return `${actionId}:${candidate?.candidate_id || ''}`
}

async function runCandidateAction(actionId, candidate) {
  const candidateId = String(candidate?.candidate_id || '').trim()
  if (!candidateId) return
  await runAction(actionId, { candidate_id: candidateId }, candidateBusyKey(actionId, candidate))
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

async function submitReflection() {
  const text = reflectionText.value.trim()
  if (!text) return
  await runAction('add_reflection', { text })
}

watch(
  () => payload.value.user_reflection_text,
  () => {
    syncReflectionText()
  },
  { immediate: true }
)
</script>

<template>
  <CardSkeleton v-if="isPending" />
  <article v-else class="daily-retrospective-card" :data-state="card.state">
    <header class="card-head">
      <div>
        <p class="card-kicker">Daily retrospective</p>
        <h3>{{ payload.local_date || '今日复盘' }}</h3>
      </div>
      <span v-if="isCompleted" class="state-badge">已完成</span>
      <span v-else-if="isError" class="state-badge tone-error">生成异常</span>
      <span v-else class="state-badge">进行中</span>
    </header>

    <section class="summary-strip">
      <span>{{ formatMinutes(segmentValue('header').total_minutes) }}</span>
      <span>{{ Number(segmentValue('header').activity_count || 0) }} 项活动</span>
      <span>{{ formatPercent(segmentValue('plan_completion').rate) }} 完成度</span>
    </section>

    <section class="section-block">
      <div class="section-head">
        <h4>计划完成度</h4>
        <span>{{ formatPercent(segmentValue('plan_completion').rate) }}</span>
      </div>
      <div v-if="segmentValue('plan_completion').tasks?.length" class="task-list">
        <div v-for="task in segmentValue('plan_completion').tasks" :key="task.task_id || task.title" class="task-row">
          <span class="task-status" :data-status="task.status">{{ planTaskLabel(task) }}</span>
          <span class="task-title">{{ task.title }}</span>
          <span v-if="task.rolled_to_date" class="task-meta">滚入 {{ task.rolled_to_date }}</span>
        </div>
      </div>
    </section>

    <section class="section-grid">
      <div class="section-block">
        <div class="section-head">
          <h4>证据概览</h4>
        </div>
        <ul class="metric-list">
          <li>practice: {{ segmentValue('evidence').practice?.session_count || 0 }}</li>
          <li>review: {{ segmentValue('evidence').review?.session_count || 0 }}</li>
          <li>concept: {{ segmentValue('evidence').concept_explained?.turn_count || 0 }}</li>
          <li>diagnostic: {{ segmentValue('evidence').diagnostic?.completed ? '已完成' : '未完成' }}</li>
          <li>self_assessment: {{ segmentValue('evidence').self_assessment?.submitted ? '已提交' : '未提交' }}</li>
          <li>plan_adoption: {{ segmentValue('evidence').plan_adoption?.count || 0 }}</li>
        </ul>
      </div>

      <div class="section-block">
        <div class="section-head">
          <h4>偏离分析</h4>
        </div>
        <p class="body-copy">
          已对齐 {{ formatPercent(segmentValue('deviation').aligned_pct) }}，临时安排 {{ formatPercent(segmentValue('deviation').ad_hoc_pct) }}
        </p>
        <p v-if="segmentValue('deviation').deviation_point_ids?.length" class="meta-copy">
          {{ segmentValue('deviation').deviation_point_ids.join(' · ') }}
        </p>
      </div>
    </section>

    <section class="section-grid">
      <div class="section-block">
        <div class="section-head">
          <h4>掌握度变化</h4>
        </div>
        <p class="body-copy">
          提升 {{ segmentValue('mastery').top_improved?.length || 0 }} 项，下降 {{ segmentValue('mastery').top_dropped?.length || 0 }} 项
        </p>
      </div>

      <div class="section-block">
        <div class="section-head">
          <h4>新增错题</h4>
        </div>
        <p class="body-copy">{{ Number(segmentValue('wrong_book').added_count || 0) }} 道</p>
      </div>
    </section>

    <section class="section-block">
      <div class="section-head">
        <h4>Streak</h4>
      </div>
      <p class="body-copy">
        连续 {{ Number(segmentValue('streak').current_streak_days || 0) }} 天，最长 {{ Number(segmentValue('streak').longest_streak_days || 0) }} 天
      </p>
      <p v-if="segmentValue('streak').previous_best_hit_today" class="meta-copy">今日刷新最长记录</p>
    </section>

    <section class="section-block summary-block">
      <div class="section-head">
        <h4>Agent 评价</h4>
      </div>
      <p v-if="isError && payload.summary_error" class="error-copy">{{ payload.summary_error }}</p>
      <p class="summary-copy">{{ agentSummary.affirmation || '正在生成评价摘要。' }}</p>
      <p class="summary-copy">{{ agentSummary.issue || '正在整理今日偏差。' }}</p>
      <p class="summary-copy">{{ agentSummary.suggestion || '正在生成可执行建议。' }}</p>
      <div v-if="hasPlanSourceExplanation" class="source-note">
        <div class="source-head">
          <h4>为什么有这些建议</h4>
          <span v-if="planSourceFocus">{{ planSourceFocus }}</span>
        </div>
        <p v-if="planSourceExplanation?.explanation" class="summary-copy">{{ planSourceExplanation.explanation }}</p>
        <div v-if="planSourceBreakdownRows.length" class="source-chip-list">
          <span v-for="row in planSourceBreakdownRows" :key="row.source" class="source-chip">
            {{ row.source }} × {{ row.count }}
          </span>
        </div>
      </div>
      <ul v-if="nextDaySuggestions.length" class="suggestion-list">
        <li v-for="suggestion in nextDaySuggestions" :key="suggestion">{{ suggestion }}</li>
      </ul>
    </section>

    <section v-if="planCandidates.length" class="section-block candidate-block">
      <div class="section-head">
        <h4>待确认计划建议</h4>
        <span>{{ planCandidates.length }} 项</span>
      </div>
      <div class="candidate-list">
        <div
          v-for="candidate in planCandidates"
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
              class="secondary-btn"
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
              {{ busyAction === candidateBusyKey('dismiss_plan_candidate', candidate) ? '处理中...' : (actionMap.get('dismiss_plan_candidate')?.label || '忽略建议') }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <section v-if="hasReflectionAction && !isCompleted" class="section-block reflection-block">
      <div class="section-head">
        <h4>用户反思</h4>
      </div>
      <textarea
        v-model="reflectionText"
        class="reflection-input"
        maxlength="2000"
        placeholder="补一段反思"
        :disabled="Boolean(busyAction)"
      />
      <button
        type="button"
        class="secondary-btn"
        :disabled="!reflectionText.trim() || Boolean(busyAction)"
        @click="submitReflection"
      >
        {{ busyAction === 'add_reflection' ? '提交中...' : (actionMap.get('add_reflection')?.label || '补一段反思') }}
      </button>
    </section>
    <section v-else-if="isCompleted && payload.user_reflection_text" class="section-block reflection-block">
      <div class="section-head">
        <h4>昨日反思</h4>
      </div>
      <p class="body-copy">{{ payload.user_reflection_text }}</p>
    </section>

    <p v-if="errorText" class="error-copy">{{ errorText }}</p>

    <footer v-if="!isCompleted" class="card-foot">
      <button
        v-if="actionMap.get('generate_next_day_plan')"
        type="button"
        class="primary-btn"
        :disabled="Boolean(busyAction)"
        @click="runAction('generate_next_day_plan')"
      >
        {{ busyAction === 'generate_next_day_plan' ? '生成中...' : (actionMap.get('generate_next_day_plan')?.label || '生成明日计划') }}
      </button>
      <button
        v-if="actionMap.get('skip_next_plan')"
        type="button"
        class="ghost-btn"
        :disabled="Boolean(busyAction)"
        @click="runAction('skip_next_plan')"
      >
        {{ busyAction === 'skip_next_plan' ? '处理中...' : (actionMap.get('skip_next_plan')?.label || '自己调') }}
      </button>
    </footer>

    <footer v-else class="card-foot completed-foot">
      <p class="completed-copy">
        已生成明日计划 {{ Number(payload.next_plan_summary?.tasks_added || 0) }} 项任务
      </p>
    </footer>
  </article>
</template>

<style scoped>
.daily-retrospective-card {
  display: grid;
  gap: 0.85rem;
  padding: 0.95rem;
  border: 1px solid color-mix(in srgb, var(--agent-warn) 18%, var(--agent-line));
  border-left: 3px solid var(--agent-warn);
  border-radius: var(--agent-radius-md);
  background: var(--agent-white);
  color: var(--agent-ink);
  box-shadow: var(--agent-shadow-card);
}

.card-head,
.section-head {
  display: flex;
  justify-content: space-between;
  gap: 0.7rem;
}

.card-kicker {
  margin: 0;
  color: var(--agent-warn);
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.card-head h3,
.section-head h4 {
  margin: 0.1rem 0 0;
  color: var(--agent-ink);
  line-height: 1.35;
}

.card-head h3 {
  font-family: var(--agent-font-display);
  font-size: 1.02rem;
}

.section-head h4 {
  font-size: 0.88rem;
}

.state-badge {
  display: inline-flex;
  align-items: center;
  min-height: 1.75rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: var(--agent-warn-bg);
  color: var(--agent-warn);
  font-size: 0.8rem;
  font-weight: 800;
}

.state-badge.tone-error {
  background: var(--agent-alert-bg);
  color: var(--agent-alert);
}

.summary-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem 0.65rem;
  color: var(--agent-ink-3);
  font-size: 0.82rem;
  font-weight: 700;
}

.section-block {
  display: grid;
  gap: 0.5rem;
  padding-top: 0.75rem;
  border-top: 1px solid var(--agent-line);
}

.section-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}

.task-list,
.metric-list,
.suggestion-list,
.candidate-list {
  display: grid;
  gap: 0.45rem;
}

.task-row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 0.45rem;
  align-items: center;
}

.task-status {
  display: inline-flex;
  align-items: center;
  min-height: 1.5rem;
  padding: 0 0.5rem;
  border-radius: 999px;
  background: var(--agent-paper);
  color: var(--agent-ink-2);
  font-size: 0.74rem;
  font-weight: 800;
}

.task-status[data-status='done'] {
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.task-status[data-status='partial'] {
  background: var(--agent-warn-bg);
  color: var(--agent-warn);
}

.task-status[data-status='skipped'] {
  background: var(--agent-paper);
  color: var(--agent-ink-3);
}

.task-title,
.task-meta,
.body-copy,
.meta-copy,
.summary-copy,
.completed-copy,
.error-copy {
  margin: 0;
  line-height: 1.55;
}

.task-title {
  color: var(--agent-ink);
  font-size: 0.84rem;
}

.task-meta,
.body-copy,
.meta-copy,
.completed-copy {
  color: var(--agent-ink-3);
  font-size: 0.8rem;
}

.summary-block {
  background: var(--agent-paper);
}

.source-note {
  display: grid;
  gap: 0.4rem;
  padding-top: 0.45rem;
}

.source-head {
  display: flex;
  justify-content: space-between;
  gap: 0.55rem;
  align-items: center;
}

.source-head h4 {
  margin: 0;
  color: var(--agent-warn);
  font-size: 0.78rem;
  line-height: 1.35;
}

.source-head span {
  color: var(--agent-warn);
  font-size: 0.76rem;
  font-weight: 800;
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
  font-size: 0.86rem;
}

.candidate-copy span {
  color: var(--agent-ink-2);
  font-size: 0.82rem;
}

.candidate-copy small {
  color: var(--agent-ink-3);
  font-size: 0.76rem;
}

.candidate-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  justify-content: flex-end;
}

.summary-copy {
  color: var(--agent-ink-2);
  font-size: 0.84rem;
}

.suggestion-list {
  padding-left: 1rem;
  color: var(--agent-plan);
  font-size: 0.82rem;
}

.reflection-block {
  background: var(--agent-paper);
}

.reflection-input {
  min-height: 5rem;
  width: 100%;
  resize: vertical;
  padding: 0.65rem 0.75rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-white);
  color: var(--agent-ink);
  font: inherit;
  line-height: 1.5;
}

.card-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}

.completed-foot {
  justify-content: flex-start;
}

.primary-btn,
.secondary-btn,
.ghost-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border-radius: 999px;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn {
  border: 1px solid rgba(239, 159, 39, 0.22);
  background: var(--agent-warn);
  color: var(--agent-white);
}

.secondary-btn,
.ghost-btn {
  border: 1px solid var(--agent-line);
  background: var(--agent-white);
  color: var(--agent-ink-2);
}

.primary-btn:disabled,
.secondary-btn:disabled,
.ghost-btn:disabled,
.reflection-input:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

.error-copy {
  color: var(--agent-alert);
  font-size: 0.82rem;
}

@media (max-width: 720px) {
  .section-grid {
    grid-template-columns: 1fr;
  }

  .task-row {
    grid-template-columns: 1fr;
  }

  .candidate-row {
    grid-template-columns: 1fr;
  }

  .candidate-actions {
    justify-content: flex-start;
  }
}
</style>
