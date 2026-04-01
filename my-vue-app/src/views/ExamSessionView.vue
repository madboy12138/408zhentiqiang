<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ExamShell from '../components/exam/ExamShell.vue'
import { useMockExamSessionStore } from '../stores/useMockExamSessionStore'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  }
})

const route = useRoute()
const router = useRouter()

const sessionIdRef = computed(() => props.sessionId)
const autoSubmitting = ref(false)

const {
  loading,
  errorText,
  saveErrorText,
  submitting,
  session,
  items,
  answersByUid,
  currentIndex,
  currentQuestion,
  currentAnswer,
  answeredCount,
  markedCount,
  remainingSeconds,
  currentSaveMessage,
  timedOutSubmissionTriggered,
  loadSession,
  selectQuestion,
  goPrev,
  goNext,
  selectChoice,
  updateSubjectiveAnswer,
  toggleMark,
  submit,
  markTimedOutSubmissionTriggered
} = useMockExamSessionStore(sessionIdRef)

async function handleSubmit() {
  await submit()
}

function resolveContextYear() {
  const sessionYear = Number(session.value?.year || 0)
  if (sessionYear > 0) return sessionYear
  const routeYear = Number(route.query.year || 0)
  return Number.isFinite(routeYear) && routeYear > 0 ? routeYear : 0
}

function handleBack() {
  const year = resolveContextYear()
  router.push({
    path: '/mock-exam',
    query: year > 0 ? { year: String(year) } : {}
  })
}

watch(
  () => session.value?.status,
  (status) => {
    // 考试是否已过期或已交卷以后端状态为准，一旦状态变化，
    // 当前路由就自动切到结果页。
    if (!status || status === 'in_progress' || !session.value?.id) return
    const year = resolveContextYear()
    router.push({
      path: `/mock-exam/result/${session.value.id}`,
      query: year > 0 ? { year: String(year) } : {}
    })
  }
)

watch(
  () => remainingSeconds.value,
  async (seconds) => {
    // 超时自动交卷放在路由层处理，这样在真正触发最后一次提交前，
    // 用户仍然停留在当前考试界面，不会提前跳转。
    if (!session.value?.id || session.value.status !== 'in_progress') return
    if (seconds > 0 || timedOutSubmissionTriggered.value) return
    markTimedOutSubmissionTriggered()
    autoSubmitting.value = true
    await handleSubmit()
    autoSubmitting.value = false
  }
)
</script>

<template>
  <section class="exam-session-view">
    <div v-if="loading" class="session-state">正在载入考试题目和已保存作答...</div>
    <div v-else-if="errorText" class="session-state error">
      <strong>考试加载失败</strong>
      <p>{{ errorText }}</p>
      <div class="state-actions">
        <button type="button" class="secondary-btn" @click="handleBack">返回首页</button>
        <button type="button" class="primary-btn" @click="loadSession(sessionId)">重新加载</button>
      </div>
    </div>

    <ExamShell
      v-else-if="session"
      :session="session"
      :questions="items"
      :current-question="currentQuestion"
      :current-answer="currentAnswer"
      :current-index="currentIndex"
      :answers-by-uid="answersByUid"
      :answered-count="answeredCount"
      :marked-count="markedCount"
      :remaining-seconds="remainingSeconds"
      :save-message="currentSaveMessage"
      :save-error-text="saveErrorText"
      :submitting="submitting"
      :auto-submitting="autoSubmitting"
      @back="handleBack"
      @select-question="selectQuestion"
      @select-option="selectChoice"
      @update-subjective-answer="updateSubjectiveAnswer"
      @toggle-mark="toggleMark"
      @prev="goPrev"
      @next="goNext"
      @submit="handleSubmit"
    />
  </section>
</template>

<style scoped>
.exam-session-view {
  display: grid;
}

.session-state {
  border: 1px solid #dbe3ee;
  border-radius: 20px;
  background: #ffffff;
  padding: 1rem 1.1rem;
  color: #334155;
}

.session-state.error {
  border-color: #fecaca;
  background: #fff7f7;
}

.session-state p {
  margin: 0.35rem 0 0;
  color: #475569;
}

.state-actions {
  margin-top: 0.9rem;
  display: flex;
  gap: 0.55rem;
}

.secondary-btn,
.primary-btn {
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
  cursor: pointer;
  padding: 0.48rem 0.88rem;
}

.secondary-btn {
  border: 1px solid #dbe3ee;
  background: #ffffff;
  color: #334155;
}

.primary-btn {
  border: 1px solid #2563eb;
  background: #2563eb;
  color: #ffffff;
}
</style>
