<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ExamShell from '../components/exam/ExamShell.vue'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'
import { normalizeExamCode } from '../router/examRouteContext'
import {
  buildMockExamLandingLocation,
  buildMockExamSessionLocation,
  buildMockExamResultLocation,
  resolveMockExamContextYear
} from '../router/mockExamRouteContext'
import { navigateBackOrReplace } from '../router/backNavigation'
import { useMockExamSessionStore } from '../stores/useMockExamSessionStore'

const props = defineProps({
  sessionId: {
    type: Number,
    required: true
  }
})

const route = useRoute()
const router = useRouter()
const { currentExamWorkspaceCard, currentExamAccentStyle } = useCurrentExamWorkspaceVisual(route)

const sessionIdRef = computed(() => props.sessionId)
const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
const autoSubmitting = ref(false)
const routeQuestionUid = computed(() => {
  const value = route.query?.questionUid
  return String(Array.isArray(value) ? value[0] : value || '').trim()
})

const {
  loading,
  errorText,
  saveErrorText,
  submitting,
  abandoning,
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
  currentSubjectiveImageState,
  timedOutSubmissionTriggered,
  submitSaveProgress,
  loadSession,
  selectQuestion,
  goPrev,
  goNext,
  selectChoice,
  updateSubjectiveAnswerMode,
  updateSubjectiveAnswer,
  uploadSubjectiveAnswerImage,
  toggleMark,
  submit,
  abandon,
  retryFailedSubmitSaves,
  markTimedOutSubmissionTriggered
} = useMockExamSessionStore(sessionIdRef, selectedExamCode)

async function handleSubmit() {
  await submit()
}

async function handleAbandon() {
  const result = await abandon()
  if (result?.status !== 'abandoned') return
  router.replace(buildMockExamLandingLocation(resolveContextYear(), selectedExamCode.value))
}

function resolveContextYear() {
  return resolveMockExamContextYear({
    sessionYear: session.value?.year,
    routeYear: route.query.year
  })
}

function handleBack() {
  navigateBackOrReplace(router, buildMockExamLandingLocation(resolveContextYear(), selectedExamCode.value))
}

function syncCurrentQuestionToRoute(questionUid) {
  const normalizedQuestionUid = String(questionUid || '').trim()
  if (!props.sessionId || !normalizedQuestionUid) return
  if (routeQuestionUid.value === normalizedQuestionUid) return
  router.replace(
    buildMockExamSessionLocation(props.sessionId, resolveContextYear(), selectedExamCode.value, normalizedQuestionUid)
  )
}

watch(
  () => [routeQuestionUid.value, items.value.map((item) => item.questionUid).join('::')],
  ([questionUid]) => {
    if (!questionUid) return
    if (currentQuestion.value?.questionUid === questionUid) return
    if (!items.value.some((item) => item.questionUid === questionUid)) return
    selectQuestion(questionUid)
  },
  { immediate: true }
)

watch(
  () => currentQuestion.value?.questionUid,
  (questionUid) => {
    if (!questionUid) return
    syncCurrentQuestionToRoute(questionUid)
  },
  { immediate: true }
)

watch(
  () => session.value?.status,
  (status) => {
    // 考试结束后直接替换到结果页，避免浏览器后退回到已结束的 session
    // 又被立刻推回结果页，形成“看似无法返回”的死 history entry。
    if (!status || status === 'in_progress' || !session.value?.id) return
    if (status === 'abandoned') {
      router.replace(buildMockExamLandingLocation(resolveContextYear(), selectedExamCode.value))
      return
    }
    router.replace(buildMockExamResultLocation(session.value.id, resolveContextYear(), selectedExamCode.value))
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
    await submit({ allowPartialSaves: true })
    autoSubmitting.value = false
  }
)
</script>

<template>
  <section class="exam-session-view" :style="currentExamAccentStyle">
    <div v-if="loading" class="session-state learn-inline-state">加载中...</div>
    <div v-else-if="errorText" class="session-state learn-inline-state is-error">
      <strong>考试加载失败</strong>
      <p>{{ errorText }}</p>
      <div class="state-actions">
        <button type="button" class="secondary-btn learn-btn learn-btn-secondary" @click="handleBack">返回</button>
        <button type="button" class="primary-btn learn-btn learn-btn-primary" @click="loadSession(sessionId)">重试</button>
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
      :current-subjective-image-state="currentSubjectiveImageState"
      :submitting="submitting"
      :abandoning="abandoning"
      :auto-submitting="autoSubmitting"
      :submit-save-progress="submitSaveProgress"
      :accent-style="currentExamAccentStyle"
      :workspace-card="currentExamWorkspaceCard"
      @back="handleBack"
      @select-question="selectQuestion"
      @select-option="selectChoice"
      @update-subjective-answer-mode="updateSubjectiveAnswerMode"
      @update-subjective-answer="updateSubjectiveAnswer"
      @upload-subjective-answer-image="uploadSubjectiveAnswerImage"
      @toggle-mark="toggleMark"
      @prev="goPrev"
      @next="goNext"
      @submit="handleSubmit"
      @abandon="handleAbandon"
      @retry-failed-saves="retryFailedSubmitSaves"
    />
  </section>
</template>

<style scoped>
.exam-session-view {
  min-height: 100dvh;
  background: #f5f6f8;
}

.session-state {
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px;
  color: #334155;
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
  min-height: 2.45rem;
}
</style>
