<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ExamShell from '../components/exam/ExamShell.vue'
import { useCurrentExamWorkspaceVisual } from '../composables/useCurrentExamWorkspaceVisual'
import { normalizeExamCode } from '../router/examRouteContext'
import {
  buildMockExamLandingLocation,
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
  retryFailedSubmitSaves,
  markTimedOutSubmissionTriggered
} = useMockExamSessionStore(sessionIdRef, selectedExamCode)

async function handleSubmit() {
  await submit()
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

watch(
  () => session.value?.status,
  (status) => {
    // 考试结束后直接替换到结果页，避免浏览器后退回到已结束的 session
    // 又被立刻推回结果页，形成“看似无法返回”的死 history entry。
    if (!status || status === 'in_progress' || !session.value?.id) return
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
      :current-subjective-image-state="currentSubjectiveImageState"
      :submitting="submitting"
      :auto-submitting="autoSubmitting"
      :submit-save-progress="submitSaveProgress"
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
      @retry-failed-saves="retryFailedSubmitSaves"
    />
  </section>
</template>

<style scoped>
.exam-session-view {
  display: grid;
  background:
    radial-gradient(circle at top left, rgba(96, 165, 250, 0.1), transparent 24%),
    linear-gradient(180deg, #f8fafc 0%, #f1f5f9 38%, #f8fafc 100%);
}

.session-state {
  border: 1px solid rgba(255, 255, 255, 0.82);
  border-radius: 24px;
  background:
    radial-gradient(circle at top right, rgba(191, 219, 254, 0.24), transparent 28%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(248, 250, 252, 0.88) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.84),
    0 18px 40px rgba(15, 23, 42, 0.055);
  backdrop-filter: blur(18px);
  padding: 1.05rem 1.14rem;
  color: #334155;
}

.session-state.error {
  border-color: rgba(254, 202, 202, 0.92);
  background:
    radial-gradient(circle at top right, rgba(254, 202, 202, 0.28), transparent 28%),
    linear-gradient(180deg, rgba(255, 247, 247, 0.96) 0%, rgba(255, 255, 255, 0.92) 100%);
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
  font-weight: 800;
  letter-spacing: -0.01em;
  cursor: pointer;
  padding: 0.54rem 0.94rem;
}

.secondary-btn {
  border: 1px solid rgba(226, 232, 240, 0.9);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.92) 100%);
  color: #334155;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.78),
    0 10px 20px rgba(148, 163, 184, 0.08);
}

.primary-btn {
  border: 1px solid #2563eb;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 56%, #1d4ed8 100%);
  color: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.28),
    0 14px 26px rgba(37, 99, 235, 0.22);
}
</style>
