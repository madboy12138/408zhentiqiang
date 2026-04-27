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
  },
  startPracticeTask: {
    type: Function,
    default: null
  },
  startReviewTask: {
    type: Function,
    default: null
  }
})

const busyAction = ref('')
const busyPracticeId = ref('')
const busyReviewId = ref('')
const busyTaskStatusId = ref('')
const busyRolloverDecision = ref('')
const errorText = ref('')

const SCOPE_LABELS = {
  user: '总调度',
  goal: '本目标',
  subject: '本学科'
}

const CONFIDENCE_LABELS = {
  high: '高置信',
  medium: '中等置信',
  low: '低置信'
}

const TASK_STATUS_LABELS = {
  pending: '待开始',
  in_progress: '进行中',
  done: '已完成',
  skipped: '已跳过',
  rolled_over: '待补做'
}

const payload = computed(() => props.card?.payload || {})
const cardMode = computed(() => {
  const mode = String(payload.value.mode || 'weekly')
  return mode === 'long_term' ? 'long_term' : 'weekly'
})
const isLongTerm = computed(() => cardMode.value === 'long_term')
const tasks = computed(() => Array.isArray(payload.value.tasks) ? payload.value.tasks : [])
const phases = computed(() => Array.isArray(payload.value.phases) ? payload.value.phases : [])
const planExamCode = computed(() => {
  const firstTask = tasks.value[0] || {}
  return String(
    payload.value.exam_code ||
      payload.value.examCode ||
      props.card?.meta?.exam_code ||
      props.card?.meta?.examCode ||
      firstTask.exam_code ||
      firstTask.examCode ||
      ''
  ).trim()
})
const scopeLabel = computed(() => SCOPE_LABELS[String(payload.value.scope || 'goal')] || '')
const confidenceLevel = computed(() => {
  const value = String(payload.value.confidence_level || '').toLowerCase()
  return CONFIDENCE_LABELS[value] ? value : ''
})
const confidenceLabel = computed(() => CONFIDENCE_LABELS[confidenceLevel.value] || '')
const isLowConfidence = computed(() => confidenceLevel.value === 'low')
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
const canAdoptPlan = computed(() => !isLongTerm.value && hasPlan.value && tasks.value.length > 0)
const rollover = computed(() => {
  const value = payload.value.rollover
  if (!value || !Array.isArray(value.task_ids) || value.task_ids.length <= 0) return null
  return value
})
const errorMessage = computed(() => {
  const message = String(payload.value.error?.message || '').trim()
  return message
})
const isGenerationFailed = computed(() => {
  if (!errorMessage.value) return false
  return isLongTerm.value ? phases.value.length === 0 : tasks.value.length === 0
})
const cardTitle = computed(() => {
  if (isGenerationFailed.value) return isLongTerm.value ? '长期路径生成失败' : '生成失败，可重新生成'
  return isLongTerm.value ? '408 备考全局路径' : '本周学习计划'
})

async function runAction(actionId, actionPayload = {}) {
  if (!props.submitAction || busyAction.value) return
  busyAction.value = actionId
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId,
      payload: actionPayload
    })
  } catch (error) {
    errorText.value = error?.message || '操作失败，请稍后重试'
  } finally {
    busyAction.value = ''
  }
}

function taskStatus(task) {
  const explicit = String(task?.status || '').trim()
  if (TASK_STATUS_LABELS[explicit]) return explicit
  if (task?.completed || task?.completed_at) return 'done'
  if (task?.skipped_at) return 'skipped'
  return 'pending'
}

function taskStatusLabel(task) {
  return TASK_STATUS_LABELS[taskStatus(task)] || '待开始'
}

function isTaskCompleted(task) {
  return taskStatus(task) === 'done'
}

function isTaskClosed(task) {
  return ['done', 'skipped'].includes(taskStatus(task))
}

function isPracticeTask(task) {
  return String(task?.task_type || '') === 'practice'
}

function isReviewTask(task) {
  return String(task?.task_type || '') === 'review'
}

function isMockExamTask(task) {
  return String(task?.task_type || '') === 'mock_exam'
}

function isLectureTask(task) {
  return String(task?.task_type || '') === 'lecture'
}

function isDiagnosticTask(task) {
  return String(task?.task_type || '') === 'diagnostic'
}

function isSupportedTask(task) {
  if (isPracticeTask(task)) return Boolean(props.startPracticeTask)
  if (isReviewTask(task)) return Boolean(props.startReviewTask)
  if (isLectureTask(task) || isDiagnosticTask(task)) return Boolean(props.submitAction)
  return false
}

function taskTypeLabel(task) {
  const labels = {
    practice: '练习',
    lecture: '讲解',
    review: '复习',
    diagnostic: '诊断',
    mock_exam: '模考'
  }
  return labels[String(task?.task_type || '')] || String(task?.task_type || '任务')
}

function phaseSubjects(phase) {
  const subjects = Array.isArray(phase?.primary_subjects) ? phase.primary_subjects : []
  return subjects.map((subject) => String(subject || '').trim()).filter(Boolean).join(' / ')
}

function taskActionLabel(task) {
  if (isTaskCompleted(task)) return '已完成'
  if (taskStatus(task) === 'skipped') return '已跳过'
  if (isPracticeTask(task)) {
    return busyPracticeId.value === String(task?.id || '') ? '打开中...' : '开始练习'
  }
  if (isReviewTask(task)) {
    return busyReviewId.value === String(task?.id || '') ? '打开中...' : '开始复习'
  }
  if (isMockExamTask(task)) {
    return '等待 Agent 编排'
  }
  if (isLectureTask(task)) return busyTaskStatusId.value === String(task?.id || '') ? '处理中...' : '开始讲解'
  if (isDiagnosticTask(task)) return busyTaskStatusId.value === String(task?.id || '') ? '处理中...' : '开始诊断'
  return '暂不支持'
}

function taskDisabled(task) {
  return (
    !isSupportedTask(task) ||
    isTaskClosed(task) ||
    Boolean(busyPracticeId.value) ||
    Boolean(busyReviewId.value) ||
    Boolean(busyTaskStatusId.value)
  )
}

async function startPractice(task) {
  if (taskDisabled(task)) return
  busyPracticeId.value = String(task.id || '')
  errorText.value = ''
  try {
    await props.startPracticeTask(task)
  } catch (error) {
    errorText.value = error?.message || '无法开始练习，请稍后重试'
  } finally {
    busyPracticeId.value = ''
  }
}

async function startReview(task) {
  if (taskDisabled(task)) return
  busyReviewId.value = String(task.id || '')
  errorText.value = ''
  try {
    await props.startReviewTask(task)
  } catch (error) {
    errorText.value = error?.message || '无法开始复习，请稍后重试'
  } finally {
    busyReviewId.value = ''
  }
}

async function runTaskStatusAction(task, status) {
  if (!props.submitAction || busyTaskStatusId.value) return
  const taskId = String(task?.id || '').trim()
  if (!taskId) return
  busyTaskStatusId.value = taskId
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId: 'set_task_status',
      payload: {
        task_id: taskId,
        status
      }
    })
  } catch (error) {
    errorText.value = error?.message || '任务状态更新失败，请稍后重试'
  } finally {
    busyTaskStatusId.value = ''
  }
}

async function runRolloverDecision(decision) {
  if (!props.submitAction || busyRolloverDecision.value) return
  const taskIds = Array.isArray(rollover.value?.task_ids) ? rollover.value.task_ids : []
  busyRolloverDecision.value = decision
  errorText.value = ''
  try {
    await props.submitAction({
      cardId: props.card.card_id,
      actionId: 'rollover_decision',
      payload: {
        decision,
        task_ids: taskIds
      }
    })
  } catch (error) {
    errorText.value = error?.message || '补做处理失败，请稍后重试'
  } finally {
    busyRolloverDecision.value = ''
  }
}

function startLecture(task) {
  if (taskDisabled(task)) return undefined
  return runTaskStatusAction(task, 'in_progress')
}

function startDiagnostic(task) {
  if (taskDisabled(task)) return undefined
  return runTaskStatusAction(task, 'in_progress')
}

function handleTaskClick(task) {
  if (isReviewTask(task)) return startReview(task)
  if (isPracticeTask(task)) return startPractice(task)
  if (isLectureTask(task)) return startLecture(task)
  if (isDiagnosticTask(task)) return startDiagnostic(task)
  return undefined
}

</script>

<template>
  <CardSkeleton v-if="isPending" />
  <article v-else class="plan-card" :data-state="card.state">
    <header class="card-head">
      <div>
        <p class="card-kicker">Plan</p>
        <h3>
          {{ cardTitle }}
          <span v-if="scopeLabel" class="scope-chip">{{ scopeLabel }}</span>
          <span
            v-if="confidenceLabel"
            class="confidence-chip"
            :data-level="confidenceLevel"
          >{{ confidenceLabel }}</span>
        </h3>
      </div>
      <span v-if="isCompleted" class="success-badge">已采纳</span>
    </header>

    <p class="rationale">{{ payload.rationale || '计划已生成。' }}</p>
    <p v-if="isLowConfidence" class="confidence-hint">补充自评或完成诊断后可重新生成更贴合的计划</p>
    <p v-if="errorMessage" class="inline-note">{{ errorMessage }}</p>

    <section v-if="isLongTerm && phases.length" class="long-term-outline">
      <section v-for="phase in phases" :key="phase.phase_id" class="phase-block">
        <div class="phase-head">
          <div>
            <p class="phase-kicker">{{ phase.phase_id }}</p>
            <h4>{{ phase.phase_name }}</h4>
          </div>
          <span>{{ phase.start_date }} - {{ phase.end_date }}</span>
        </div>
        <p v-if="phaseSubjects(phase)" class="phase-subjects">主攻科：{{ phaseSubjects(phase) }}</p>
        <div class="phase-columns">
          <div>
            <p class="phase-section-title">阶段目标</p>
            <ul>
              <li v-for="goal in phase.goals || []" :key="`${phase.phase_id}-goal-${goal}`">{{ goal }}</li>
            </ul>
          </div>
          <div>
            <p class="phase-section-title">关键里程碑</p>
            <ul>
              <li
                v-for="milestone in phase.key_milestones || []"
                :key="`${phase.phase_id}-milestone-${milestone}`"
              >{{ milestone }}</li>
            </ul>
          </div>
        </div>
      </section>
    </section>

    <section v-if="!isLongTerm && rollover" class="rollover-panel">
      <div>
        <p class="rollover-kicker">补做决策</p>
        <strong>{{ rollover.task_count || rollover.task_ids.length }} 项任务未完成</strong>
      </div>
      <div class="rollover-actions">
        <button type="button" :disabled="Boolean(busyRolloverDecision)" @click="runRolloverDecision('today')">
          {{ busyRolloverDecision === 'today' ? '处理中...' : '补做到今天' }}
        </button>
        <button type="button" :disabled="Boolean(busyRolloverDecision)" @click="runRolloverDecision('next_week')">
          {{ busyRolloverDecision === 'next_week' ? '处理中...' : '挪到下周' }}
        </button>
        <button type="button" :disabled="Boolean(busyRolloverDecision)" @click="runRolloverDecision('skip')">
          {{ busyRolloverDecision === 'skip' ? '处理中...' : '跳过' }}
        </button>
        <button type="button" :disabled="Boolean(busyRolloverDecision)" @click="runRolloverDecision('manual')">
          {{ busyRolloverDecision === 'manual' ? '处理中...' : '手动处理' }}
        </button>
      </div>
    </section>

    <div
      v-if="!isLongTerm && planExamCode"
      class="plan-exam-context"
    >
      <span>当前 MVP</span>
      <strong>{{ planExamCode }} 考研 Agent</strong>
    </div>

    <div v-if="!isLongTerm && groupedTasks.length" class="task-groups">
      <section v-for="group in groupedTasks" :key="group.date" class="task-day">
        <h4>{{ group.date }}</h4>
        <ul>
          <li v-for="task in group.items" :key="task.id || `${group.date}-${task.title}`" class="task-item">
            <button
              type="button"
              class="task-button"
              :data-completed="isTaskCompleted(task)"
              :data-supported="isSupportedTask(task)"
              :data-status="taskStatus(task)"
              :disabled="taskDisabled(task)"
              @click="handleTaskClick(task)"
            >
              <span class="section-chip">{{ task.section }}</span>
              <span class="task-copy">
                <span class="task-title">{{ task.title }}</span>
                <span class="task-meta">
                  {{ taskTypeLabel(task) }} · {{ task.estimated_minutes }} 分钟
                  <span class="task-status" :data-status="taskStatus(task)">{{ taskStatusLabel(task) }}</span>
                </span>
              </span>
              <span class="task-action">{{ taskActionLabel(task) }}</span>
            </button>
            <div v-if="submitAction" class="task-status-actions">
              <button
                v-if="!isTaskCompleted(task)"
                type="button"
                :disabled="Boolean(busyTaskStatusId)"
                @click.stop="runTaskStatusAction(task, 'done')"
              >
                完成
              </button>
              <button
                v-if="taskStatus(task) !== 'skipped'"
                type="button"
                :disabled="Boolean(busyTaskStatusId)"
                @click.stop="runTaskStatusAction(task, 'skipped')"
              >
                跳过
              </button>
              <button
                v-if="isTaskClosed(task)"
                type="button"
                :disabled="Boolean(busyTaskStatusId)"
                @click.stop="runTaskStatusAction(task, 'pending')"
              >
                重新打开
              </button>
            </div>
          </li>
        </ul>
      </section>
    </div>
    <div v-else-if="!isLongTerm" class="empty-plan">暂无可采纳任务</div>

    <footer v-if="!isLongTerm" class="card-foot">
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
      <button
        v-if="!isCompleted && hasPlan"
        type="button"
        class="primary-btn"
        :disabled="Boolean(busyAction) || !canAdoptPlan"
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
  gap: 0.75rem;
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
  margin: 0.12rem 0 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.04rem;
  line-height: 1.35;
}

.success-badge {
  display: inline-flex;
  align-items: center;
  height: 1.8rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: var(--agent-video-bg);
  color: var(--agent-video);
  font-size: 0.82rem;
  font-weight: 800;
}

.scope-chip {
  display: inline-flex;
  align-items: center;
  margin-left: 0.5rem;
  padding: 0.14rem 0.48rem;
  border-radius: 999px;
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
  font-size: 0.72rem;
  font-weight: 800;
  vertical-align: middle;
}

.confidence-chip {
  display: inline-flex;
  align-items: center;
  margin-left: 0.4rem;
  padding: 0.14rem 0.48rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 800;
  vertical-align: middle;
}

.confidence-chip[data-level='high'] {
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.confidence-chip[data-level='medium'] {
  background: var(--agent-warn-bg);
  color: var(--agent-warn);
}

.confidence-chip[data-level='low'] {
  background: var(--agent-test-bg);
  color: var(--agent-test);
}

.confidence-hint {
  margin: 0;
  padding: 0.45rem 0.6rem;
  border-left: 3px solid var(--agent-warn);
  background: var(--agent-warn-bg);
  color: var(--agent-ink-2);
  font-size: 0.82rem;
  line-height: 1.45;
}

.rationale,
.inline-note,
.inline-error {
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.5;
}

.rationale {
  color: var(--agent-ink-2);
}

.long-term-outline {
  display: grid;
  gap: 0.72rem;
}

.phase-block {
  display: grid;
  gap: 0.58rem;
  padding: 0.72rem 0.78rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-paper);
}

.phase-head {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  align-items: flex-start;
}

.phase-kicker,
.phase-section-title {
  margin: 0;
  color: var(--agent-plan);
  font-family: var(--agent-font-mono);
  font-size: 0.7rem;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.phase-head h4 {
  margin: 0.08rem 0 0;
  color: var(--agent-ink);
  font-size: 0.96rem;
  line-height: 1.35;
}

.phase-head span {
  flex: 0 0 auto;
  color: var(--agent-ink-3);
  font-size: 0.78rem;
  line-height: 1.45;
}

.phase-subjects {
  margin: 0;
  color: var(--agent-ink-2);
  font-size: 0.84rem;
  font-weight: 700;
}

.phase-columns {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}

.phase-columns ul {
  display: grid;
  gap: 0.32rem;
  margin: 0.32rem 0 0;
  padding-left: 1rem;
  color: var(--agent-ink-2);
  font-size: 0.84rem;
  line-height: 1.5;
}

.rollover-panel {
  display: grid;
  gap: 0.55rem;
  padding: 0.7rem 0.75rem;
  border: 1px solid color-mix(in srgb, var(--agent-warn) 22%, var(--agent-line));
  border-radius: var(--agent-radius-sm);
  background: var(--agent-warn-bg);
}

.rollover-kicker {
  margin: 0 0 0.12rem;
  color: var(--agent-warn);
  font-size: 0.72rem;
  font-weight: 800;
}

.rollover-panel strong {
  color: var(--agent-ink);
  font-size: 0.92rem;
}

.rollover-actions,
.task-status-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.rollover-actions button,
.task-status-actions button {
  min-height: 2rem;
  padding: 0 0.62rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-white);
  color: var(--agent-ink-2);
  font-size: 0.78rem;
  font-weight: 700;
  cursor: pointer;
}

.rollover-actions button:disabled,
.task-status-actions button:disabled {
  cursor: not-allowed;
  opacity: 0.56;
}

.inline-note {
  color: var(--agent-warn);
}

.inline-error {
  color: var(--agent-alert);
}

.task-groups {
  display: grid;
  gap: 0.7rem;
}

.plan-exam-context {
  margin-top: 0.1rem;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem;
  padding: 0.58rem 0.7rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-plan-bg);
  color: var(--agent-ink-2);
  font-size: 0.82rem;
  line-height: 1.4;
}

.plan-exam-context strong {
  color: var(--agent-plan);
  font-weight: 800;
}

.task-day {
  display: grid;
  gap: 0.45rem;
  padding-top: 0.65rem;
  border-top: 1px solid var(--agent-line);
}

.task-day h4 {
  margin: 0;
  color: var(--agent-ink-3);
  font-size: 0.82rem;
}

.task-day ul {
  display: grid;
  gap: 0.58rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.task-item {
  display: grid;
  gap: 0.35rem;
}

.task-button {
  width: 100%;
  display: grid;
  grid-template-columns: 2.4rem minmax(0, 1fr) auto;
  gap: 0.55rem;
  align-items: center;
  min-height: 3.2rem;
  padding: 0.5rem 0.55rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-paper);
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease, transform 0.2s ease;
}

.task-button:hover:not(:disabled) {
  transform: translateY(-1px);
  border-color: color-mix(in srgb, var(--agent-plan) 26%, var(--agent-line));
  background: var(--agent-plan-bg);
}

.task-button:disabled {
  cursor: not-allowed;
}

.task-button[data-supported='false'] {
  color: var(--agent-ink-3);
  background: var(--agent-paper);
}

.task-button[data-supported='true'][data-state='review'] {
  border-color: rgba(234, 88, 12, 0.18);
}

.task-button[data-completed='true'] {
  border-color: rgba(29, 158, 117, 0.25);
  background: var(--agent-video-bg);
}

.task-button[data-status='skipped'] {
  border-color: color-mix(in srgb, var(--agent-line) 82%, var(--agent-ink-3));
  background: var(--agent-paper);
  color: var(--agent-ink-3);
}

.task-button[data-status='rolled_over'] {
  border-color: color-mix(in srgb, var(--agent-warn) 24%, var(--agent-line));
  background: var(--agent-warn-bg);
}

.section-chip {
  display: inline-grid;
  place-items: center;
  min-height: 1.65rem;
  border-radius: 8px;
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
  font-size: 0.75rem;
  font-weight: 800;
}

.task-copy {
  display: grid;
  gap: 0.14rem;
  min-width: 0;
}

.task-title {
  margin: 0;
  color: var(--agent-ink);
  font-size: 0.88rem;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.task-meta {
  color: var(--agent-ink-3);
  font-size: 0.78rem;
}

.task-status {
  display: inline-flex;
  align-items: center;
  margin-left: 0.35rem;
  padding: 0.06rem 0.32rem;
  border-radius: var(--agent-radius-sm);
  background: var(--agent-paper);
  color: var(--agent-ink-3);
  font-size: 0.72rem;
  font-weight: 800;
}

.task-status[data-status='done'] {
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.task-status[data-status='in_progress'],
.task-status[data-status='rolled_over'] {
  background: var(--agent-warn-bg);
  color: var(--agent-warn);
}

.task-action {
  justify-self: end;
  min-width: 4.4rem;
  color: var(--agent-plan);
  font-size: 0.78rem;
  font-weight: 800;
  text-align: right;
}

.task-button:disabled .task-action {
  color: var(--agent-ink-3);
}

.task-button[data-completed='true'] .task-action {
  color: var(--agent-video);
}

.empty-plan {
  padding: 0.75rem 0.8rem;
  border: 1px dashed color-mix(in srgb, var(--agent-line) 70%, var(--agent-ink-4));
  border-radius: var(--agent-radius-sm);
  color: var(--agent-ink-3);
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
  border-radius: 999px;
  font-size: 0.9rem;
  font-weight: 700;
  cursor: pointer;
}

.primary-btn {
  border: 1px solid rgba(24, 95, 165, 0.2);
  background: var(--agent-plan);
  color: var(--agent-white);
}

.secondary-btn {
  border: 1px solid var(--agent-line);
  background: var(--agent-white);
  color: var(--agent-ink-2);
}

.primary-btn:disabled,
.secondary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

@media (max-width: 640px) {
  .phase-head,
  .phase-columns {
    grid-template-columns: 1fr;
  }

  .phase-head {
    display: grid;
  }

  .phase-head span {
    white-space: normal;
  }
}
</style>
