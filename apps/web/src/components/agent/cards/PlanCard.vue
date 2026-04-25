<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import ExamWorkspaceCard from '../../workspace/ExamWorkspaceCard.vue'
import { buildMockExamLandingLocation, normalizeMockExamYear } from '../../../router/mockExamRouteContext'
import { buildWorkspaceDisplayCard } from '../../../utils/examWorkspaceVisuals'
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
const busyMockExamId = ref('')
const errorText = ref('')
const router = useRouter()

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

const payload = computed(() => props.card?.payload || {})
const tasks = computed(() => Array.isArray(payload.value.tasks) ? payload.value.tasks : [])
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
const planWorkspaceCard = computed(() => buildWorkspaceDisplayCard(planExamCode.value))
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
const errorMessage = computed(() => {
  const message = String(payload.value.error?.message || '').trim()
  if (!message) return ''
  const technicalPatterns = [
    /validation error/i,
    /GeneratedPlan/,
    /pydantic/i,
    /input_value=/i,
    /type=value_error/i,
    /errors\.pydantic\.dev/i
  ]
  return technicalPatterns.some((pattern) => pattern.test(message))
    ? '计划生成结果不完整，请点击重新生成。'
    : message
})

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

function isTaskCompleted(task) {
  return Boolean(task?.completed || task?.completed_at)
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

function resolveMockExamYear(task) {
  return normalizeMockExamYear(task?.mock_exam_year ?? task?.mockExamYear)
}

function resolveTaskExamCode(task) {
  return String(task?.exam_code || task?.examCode || planWorkspaceCard.value?.code || '408').trim()
}

function isSupportedTask(task) {
  if (isPracticeTask(task)) return Boolean(props.startPracticeTask)
  if (isReviewTask(task)) return Boolean(props.startReviewTask)
  if (isMockExamTask(task)) return resolveMockExamYear(task) > 0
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

function taskActionLabel(task) {
  if (isTaskCompleted(task)) return '已完成'
  if (isPracticeTask(task)) {
    return busyPracticeId.value === String(task?.id || '') ? '打开中...' : '开始练习'
  }
  if (isReviewTask(task)) {
    return busyReviewId.value === String(task?.id || '') ? '打开中...' : '开始复习'
  }
  if (isMockExamTask(task)) {
    return busyMockExamId.value === String(task?.id || '') ? '打开中...' : '进入模考'
  }
  return '暂不支持'
}

function taskDisabled(task) {
  return (
    !isSupportedTask(task) ||
    isTaskCompleted(task) ||
    Boolean(busyPracticeId.value) ||
    Boolean(busyReviewId.value) ||
    Boolean(busyMockExamId.value)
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

async function startMockExam(task) {
  if (taskDisabled(task)) return
  const year = resolveMockExamYear(task)
  if (!year) return
  busyMockExamId.value = String(task.id || '')
  errorText.value = ''
  try {
    await router.push(buildMockExamLandingLocation(year, resolveTaskExamCode(task)))
  } catch (error) {
    errorText.value = error?.message || '无法进入模考，请稍后重试'
  } finally {
    busyMockExamId.value = ''
  }
}

function handleTaskClick(task) {
  if (isMockExamTask(task)) return startMockExam(task)
  if (isReviewTask(task)) return startReview(task)
  if (isPracticeTask(task)) return startPractice(task)
  // TODO(plan-module-rebuild): lecture / diagnostic 任务分支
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
          14 天学习计划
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

    <ExamWorkspaceCard
      v-if="planWorkspaceCard"
      class="plan-exam-context"
      variant="compact"
      :card="planWorkspaceCard"
      :show-primary="false"
    />

    <div v-if="groupedTasks.length" class="task-groups">
      <section v-for="group in groupedTasks" :key="group.date" class="task-day">
        <h4>{{ group.date }}</h4>
        <ul>
          <li v-for="task in group.items" :key="task.id || `${group.date}-${task.title}`">
            <button
              type="button"
              class="task-button"
              :data-completed="isTaskCompleted(task)"
              :data-supported="isSupportedTask(task)"
              :disabled="taskDisabled(task)"
              @click="handleTaskClick(task)"
            >
              <span class="section-chip">{{ task.section }}</span>
              <span class="task-copy">
                <span class="task-title">{{ task.title }}</span>
                <span class="task-meta">{{ taskTypeLabel(task) }} · {{ task.estimated_minutes }} 分钟</span>
              </span>
              <span class="task-action">{{ taskActionLabel(task) }}</span>
            </button>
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
  gap: 0.45rem;
  margin: 0;
  padding: 0;
  list-style: none;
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
</style>
