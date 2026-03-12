<script setup>
import { computed, defineAsyncComponent, onMounted, ref, watch } from 'vue'
import QuestionList from './components/QuestionList.vue'
import QuestionDrawer from './components/QuestionDrawer.vue'
import AppTopBar from './components/AppTopBar.vue'
import BoardModePanel from './components/BoardModePanel.vue'
import LoginDialog from './components/LoginDialog.vue'
import ForgotPasswordDialog from './components/ForgotPasswordDialog.vue'
import AvatarDialog from './components/AvatarDialog.vue'
import StickyStatsBar from './components/StickyStatsBar.vue'
import { fetchQuestionYears } from './services/questionApi'
import { useAuth } from './composables/useAuth'
import { useBoardActions } from './composables/useBoardActions'
import { useBoardUiState } from './composables/useBoardUiState'
import { usePracticeSession } from './composables/usePracticeSession'
import { useQuestionBoardData } from './composables/useQuestionBoardData'
import { useStickySentinel } from './composables/useStickySentinel'
import { useWrongCollection } from './composables/useWrongCollection'

const SpecialPracticeView = defineAsyncComponent(() => import('./views/SpecialPracticeView.vue'))
const WrongCollectionView = defineAsyncComponent(() => import('./views/WrongCollectionView.vue'))

const {
  selectedYear,
  selectedQuestionId,
  selectedTag,
  viewMode,
  activeFilter,
  filterMode,
  selectQuestion,
  selectQuestionFromAny,
  closeDrawer,
  changeStatsFilter,
  changeFilterMode,
  selectWrongQuestion
} = useBoardUiState(2026)

const { isStatsStuck, stickySentinel } = useStickySentinel()

const {
  isLoggedIn,
  userName,
  userAvatar,
  loginDialogOpen,
  loginLoading,
  loginError,
  authDialogMode,
  forgotDialogOpen,
  forgotLoading,
  forgotError,
  forgotDevCode,
  forgotSuccess,
  avatarDialogOpen,
  avatarSaving,
  avatarError,
  accountDeleting,
  accountDeleteError,
  openLoginDialog,
  closeLoginDialog,
  openForgotDialog,
  closeForgotDialog,
  openAvatarDialog,
  closeAvatarDialog,
  updateAuthDialogMode,
  submitAuth,
  sendResetCode,
  submitResetPassword,
  saveAvatar,
  deleteAccount,
  logout
} = useAuth()

const years = ref([])
const questionMode = ref('review')

const subjectConfig = [
  { key: 'ds', name: '数据结构', icon: '🧩', tone: 'ds' },
  { key: 'co', name: '计算机组成原理', icon: '🧠', tone: 'co' },
  { key: 'os', name: '操作系统', icon: '⚙️', tone: 'os' },
  { key: 'cn', name: '计算机网络', icon: '🌐', tone: 'cn' }
]

const {
  questionStatus,
  choiceAnswers,
  submittedMap,
  questionKey,
  selectedOptionFor,
  submittedFor,
  analysisVisibleFor,
  setChoiceFor,
  setTagFor,
  submitForQuestion,
  toggleAnalysisFor,
  syncQuestionStatusFromServer,
  resetQuestionStatus
} = usePracticeSession(selectedYear)

const {
  wrongCollection,
  markWrongCollectionByKey,
  toggleWrongByKey,
  formatCollectionTime,
  syncWrongCollectionFromServer,
  resetWrongCollection
} = useWrongCollection()

const {
  selectedQuestion,
  questionList,
  allQuestionsWithState,
  wrongGroupedBySubject,
  questionEmptyText,
  specialEmptyText,
  drawerIdList
} = useQuestionBoardData({
  years,
  selectedYear,
  selectedQuestionId,
  viewMode,
  subjectConfig,
  questionStatus,
  choiceAnswers,
  submittedMap,
  wrongCollection,
  questionKey,
  formatCollectionTime
})

const selectedOption = computed(() => {
  if (!selectedQuestionId.value) return ''
  return selectedOptionFor(selectedQuestionId.value)
})

const currentSubmitted = computed(() => {
  if (!selectedQuestionId.value) return false
  return submittedFor(selectedQuestionId.value)
})

const currentShowAnalysis = computed(() => {
  if (!selectedQuestionId.value) return false
  return analysisVisibleFor(selectedQuestionId.value)
})

const {
  selectQuestionById,
  navigateQuestionById,
  selectQuestionFromPayload,
  selectWrongQuestionItem,
  applyTag,
  toggleWrongCollection,
  toggleWrongCollectionByYear,
  onSelectOption,
  submitAnswer,
  toggleAnalysis
} = useBoardActions({
  selectedTag,
  selectedQuestionId,
  selectedQuestion,
  questionStatus,
  questionKey,
  selectQuestion,
  selectQuestionFromAny,
  selectWrongQuestion,
  setTagFor,
  markWrongCollectionByKey,
  toggleWrongByKey,
  setChoiceFor,
  submitForQuestion,
  toggleAnalysisFor,
  questionModeRef: questionMode
})

async function initQuestionYears() {
  try {
    const remoteYears = await fetchQuestionYears()
    years.value = remoteYears
    if (remoteYears.length > 0 && !remoteYears.includes(selectedYear.value)) {
      selectedYear.value = remoteYears[0]
    }
  } catch {
    years.value = []
  }
}

onMounted(() => {
  initQuestionYears()
})

watch(
  () => isLoggedIn.value,
  (loggedIn) => {
    if (loggedIn) {
      syncQuestionStatusFromServer()
      syncWrongCollectionFromServer()
      return
    }
    resetQuestionStatus()
    resetWrongCollection()
  },
  { immediate: true }
)

async function handleLoginSubmit(payload) {
  await submitAuth(payload)
}

async function handleRequestResetCode(account) {
  await sendResetCode(account)
}

async function handleResetPassword(payload) {
  await submitResetPassword(payload)
}

async function handleAvatarSubmit(avatar) {
  await saveAvatar(avatar)
}

async function handleDeleteAccount(password) {
  await deleteAccount(password)
}
</script>

<template>
  <div class="page" :class="{ 'detail-open': Boolean(selectedQuestion) }">
    <AppTopBar
      :view-mode="viewMode"
      :is-logged-in="isLoggedIn"
      :user-name="userName"
      :user-avatar="userAvatar"
      @update:view-mode="(mode) => (viewMode = mode)"
      @login-click="openLoginDialog"
      @change-avatar-click="openAvatarDialog"
      @logout-click="logout"
    />

    <main class="main">
      <BoardModePanel
        :view-mode="viewMode"
        :years="years"
        :selected-year="selectedYear"
        @update:selected-year="(nextYear) => (selectedYear = nextYear)"
      />

      <div ref="stickySentinel" class="sticky-sentinel" aria-hidden="true"></div>

      <StickyStatsBar
        v-if="viewMode === 'year'"
        :year="selectedYear"
        :questions="questionList"
        :active-filter="activeFilter"
        :filter-mode="filterMode"
        :stuck="isStatsStuck"
        @change-filter="changeStatsFilter"
        @toggle-filter-mode="changeFilterMode"
      />

      <SpecialPracticeView
        v-if="viewMode === 'special'"
        :subject-config="subjectConfig"
        :questions="allQuestionsWithState"
        :selected-question-id="selectedQuestionId"
        :selected-year="selectedYear"
        :empty-text="specialEmptyText"
        @select="selectQuestionFromPayload"
      />

      <WrongCollectionView
        v-else-if="viewMode === 'wrong'"
        :groups="wrongGroupedBySubject"
        :selected-year="selectedYear"
        :selected-question-id="selectedQuestionId"
        @select="selectWrongQuestionItem"
        @toggle-wrong="({ year, id }) => toggleWrongCollectionByYear(year, id)"
      />

      <QuestionList
        v-else
        :questions="questionList"
        :active-status-filter="activeFilter"
        :filter-mode="filterMode"
        :selected-question-id="selectedQuestionId"
        :empty-text="questionEmptyText"
        @select="selectQuestionById"
        @toggle-wrong="toggleWrongCollection"
      />
    </main>

    <footer class="footer">
      © 2026 408 真题墙 · All rights reserved. 本站内容仅用于学习交流。
    </footer>

    <QuestionDrawer
      :question="selectedQuestion"
      :is-open="Boolean(selectedQuestion)"
      :mode="questionMode"
      :current-id="selectedQuestionId"
      :current-user-name="userName"
      :current-user-avatar="userAvatar"
      :id-list="drawerIdList"
      :selected-option="selectedOption"
      :submitted="currentSubmitted"
      :show-analysis="currentShowAnalysis"
      :selected-tag="selectedTag"
      :is-wrong-collected="selectedQuestion ? Boolean(wrongCollection[questionKey(selectedQuestion.id)]?.collected) : false"
      @close="closeDrawer"
      @navigate-id="navigateQuestionById"
      @select-option="onSelectOption"
      @submit-answer="submitAnswer"
      @toggle-analysis="toggleAnalysis"
      @apply-tag="applyTag"
      @toggle-wrong="selectedQuestion && toggleWrongCollection(selectedQuestion.id)"
    />

    <LoginDialog
      :is-open="loginDialogOpen"
      :mode="authDialogMode"
      :loading="loginLoading"
      :error-text="loginError"
      @close="closeLoginDialog"
      @update:mode="updateAuthDialogMode"
      @submit="handleLoginSubmit"
      @forgot-password="openForgotDialog"
    />

    <ForgotPasswordDialog
      :is-open="forgotDialogOpen"
      :loading="forgotLoading"
      :error-text="forgotError"
      :success-text="forgotSuccess"
      :dev-code="forgotDevCode"
      @close="closeForgotDialog"
      @request-code="handleRequestResetCode"
      @submit="handleResetPassword"
    />

    <AvatarDialog
      :is-open="avatarDialogOpen"
      :user-name="userName"
      :current-avatar="userAvatar"
      :loading="avatarSaving"
      :error-text="avatarError"
      :delete-loading="accountDeleting"
      :delete-error-text="accountDeleteError"
      @close="closeAvatarDialog"
      @submit="handleAvatarSubmit"
      @delete-account="handleDeleteAccount"
    />
  </div>
</template>

<style scoped src="./styles/app-shell.css"></style>
