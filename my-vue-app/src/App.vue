<script setup>
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import QuestionList from './components/QuestionList.vue'
import QuestionDrawer from './components/QuestionDrawer.vue'
import AppTopBar from './components/AppTopBar.vue'
import BoardModePanel from './components/BoardModePanel.vue'
import LoginDialog from './components/LoginDialog.vue'
import ForgotPasswordDialog from './components/ForgotPasswordDialog.vue'
import AvatarDialog from './components/AvatarDialog.vue'
import StickyStatsBar from './components/StickyStatsBar.vue'
import LearningStatsPanel from './components/LearningStatsPanel.vue'
import { fetchQuestionYears } from './services/questionApi'
import { fetchOverviewStats } from './services/statsApi'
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
  userAccount,
  userAvatar,
  userAvatarValue,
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
  avatarUploading,
  avatarError,
  avatarSuccess,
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
  saveProfile,
  uploadAvatarFile,
  deleteAccount,
  logout
} = useAuth()

const years = ref([])
const questionMode = ref('review')
const userStats = ref(null)
const userStatsLoading = ref(false)
const specialDrawerEntries = ref([])
let userStatsRefreshTimer = 0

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
} = usePracticeSession(selectedYear, isLoggedIn)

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

const currentDrawerNavList = computed(() => {
  if (viewMode.value === 'special') {
    return specialDrawerEntries.value
  }
  return drawerIdList.value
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
  isLoggedInRef: isLoggedIn,
  onRequireLogin: openLoginDialog,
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

function handleViewModeChange(mode) {
  if (mode === 'wrong' && !isLoggedIn.value) {
    openLoginDialog()
    return
  }
  viewMode.value = mode
}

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

async function syncUserStats() {
  if (!isLoggedIn.value) {
    userStats.value = null
    userStatsLoading.value = false
    return
  }

  userStatsLoading.value = true
  try {
    userStats.value = await fetchOverviewStats()
  } catch {
    userStats.value = null
  } finally {
    userStatsLoading.value = false
  }
}

function scheduleUserStatsRefresh(delay = 500) {
  if (!isLoggedIn.value) return
  window.clearTimeout(userStatsRefreshTimer)
  userStatsRefreshTimer = window.setTimeout(() => {
    userStatsRefreshTimer = 0
    syncUserStats()
  }, delay)
}

onMounted(() => {
  initQuestionYears()
})

onBeforeUnmount(() => {
  window.clearTimeout(userStatsRefreshTimer)
})

watch(
  () => isLoggedIn.value,
  (loggedIn) => {
    if (loggedIn) {
      syncQuestionStatusFromServer()
      syncWrongCollectionFromServer()
      syncUserStats()
      return
    }
    if (viewMode.value === 'wrong') {
      viewMode.value = 'year'
    }
    window.clearTimeout(userStatsRefreshTimer)
    resetQuestionStatus()
    resetWrongCollection()
    userStats.value = null
  },
  { immediate: true }
)

watch(
  [questionStatus, submittedMap, wrongCollection],
  () => {
    scheduleUserStatsRefresh()
  },
  { deep: true }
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

async function handleAvatarSubmit(payload) {
  await saveProfile(payload)
}

async function handleAvatarUpload(file) {
  await uploadAvatarFile(file)
}

async function handleDeleteAccount(password) {
  await deleteAccount(password)
}

function syncSpecialDrawerEntries(entries) {
  specialDrawerEntries.value = Array.isArray(entries) ? entries : []
}
</script>

<template>
  <div class="page" :class="{ 'detail-open': Boolean(selectedQuestion) }">
    <AppTopBar
      :view-mode="viewMode"
      :is-logged-in="isLoggedIn"
      :user-name="userName"
      :user-avatar="userAvatar"
      @update:view-mode="handleViewModeChange"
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

      <LearningStatsPanel
        v-if="isLoggedIn && viewMode === 'wrong'"
        :loading="userStatsLoading"
        :stats="userStats"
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
        @sync-drawer-list="syncSpecialDrawerEntries"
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
        :is-logged-in="isLoggedIn"
        @select="selectQuestionById"
        @toggle-wrong="toggleWrongCollection"
        @require-login="openLoginDialog"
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
      :current-year="selectedYear"
      :current-user-name="userName"
      :current-user-avatar="userAvatar"
      :id-list="currentDrawerNavList"
      :selected-option="selectedOption"
      :submitted="currentSubmitted"
      :show-analysis="currentShowAnalysis"
      :selected-tag="selectedTag"
      :is-logged-in="isLoggedIn"
      :is-wrong-collected="selectedQuestion ? Boolean(wrongCollection[questionKey(selectedQuestion.id)]?.collected) : false"
      @close="closeDrawer"
      @navigate-id="navigateQuestionById"
      @select-option="onSelectOption"
      @submit-answer="submitAnswer"
      @toggle-analysis="toggleAnalysis"
      @apply-tag="applyTag"
      @toggle-wrong="selectedQuestion && toggleWrongCollection(selectedQuestion.id)"
      @require-login="openLoginDialog"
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
      :user-account="userAccount"
      :current-avatar="userAvatar"
      :current-avatar-value="userAvatarValue"
      :stats="userStats"
      :stats-loading="userStatsLoading"
      :loading="avatarSaving"
      :upload-loading="avatarUploading"
      :error-text="avatarError"
      :success-text="avatarSuccess"
      :delete-loading="accountDeleting"
      :delete-error-text="accountDeleteError"
      @close="closeAvatarDialog"
      @submit="handleAvatarSubmit"
      @upload-avatar="handleAvatarUpload"
      @delete-account="handleDeleteAccount"
    />
  </div>
</template>

<style scoped src="./styles/app-shell.css"></style>
