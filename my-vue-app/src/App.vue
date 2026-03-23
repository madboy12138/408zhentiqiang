<script setup>
// 引入Vue 组合式 API 常用工具
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
// 引入子组件
import QuestionDrawer from './components/QuestionDrawer.vue'
import AppTopBar from './components/AppTopBar.vue'
import LoginDialog from './components/LoginDialog.vue'
import ForgotPasswordDialog from './components/ForgotPasswordDialog.vue'
import AvatarDialog from './components/AvatarDialog.vue'
import LearningStatsPanel from './components/LearningStatsPanel.vue'
// 引入 API 请求函数，这是和后端交互的函数
import { fetchQuestionYears } from './services/questionApi'
import { fetchOverviewStats } from './services/statsApi'
import { fetchExamYearlyStats } from './services/examApi'

import { useAuth } from './composables/useAuth'
import { useBoardActions } from './composables/useBoardActions'
import { useBoardUiState } from './composables/useBoardUiState'
import { usePracticeSession } from './composables/usePracticeSession'
import { useQuestionBoardData } from './composables/useQuestionBoardData'
import { useWrongCollection } from './composables/useWrongCollection'
import { buildQuestionNavEntry, getQuestionKey } from './utils/questionIdentity'
import { subscribeQuestionBankUpdates } from './utils/questionBankSync'

// 次级工作区按需异步加载，避免学习端首屏把所有页面都打进初始包。
const SpecialPracticeView = defineAsyncComponent(() => import('./views/SpecialPracticeView.vue'))
const WrongCollectionView = defineAsyncComponent(() => import('./views/WrongCollectionView.vue'))
const MockExamView = defineAsyncComponent(() => import('./views/MockExamView.vue'))

// 顶层 UI 状态：当前年份、当前题目、当前工作区以及抽屉开关都在这一层统一编排。
const {
  selectedYear,
  selectedQuestionUid,
  selectedTag,
  viewMode,
  selectQuestion,
  selectQuestionFromAny,
  closeDrawer,
  selectWrongQuestion
} = useBoardUiState(2026)

// 认证相关状态和弹窗动作集中放在 useAuth，App.vue 只做总装配。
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
const examStats = ref(null)
const examStatsLoading = ref(false)
const specialDrawerEntries = ref([])
const practiceOpenedFromWrongBook = ref(false)
let userStatsRefreshTimer = 0
let unsubscribeQuestionBankUpdates = () => {}

// 前端目前按四科组织练题、错题分组和专项刷题入口。
const subjectConfig = [
  { key: 'ds', name: '数据结构', icon: '🧩', tone: 'ds' },
  { key: 'co', name: '计算机组成原理', icon: '🧠', tone: 'co' },
  { key: 'os', name: '操作系统', icon: '⚙️', tone: 'os' },
  { key: 'cn', name: '计算机网络', icon: '🌐', tone: 'cn' }
]

// 做题会话态：标签、已选答案、已提交状态、主观题草稿与提交记录恢复。
const {
  questionStatus,
  choiceAnswers,
  submittedMap,
  submissionMetaMap,
  questionKey,
  selectedOptionFor,
  submittedFor,
  analysisVisibleFor,
  subjectiveDraftFor,
  subjectiveAnswerFor,
  submissionMetaFor,
  setChoiceFor,
  setSubjectiveDraftFor,
  setTagFor,
  submitForQuestion,
  toggleAnalysisFor,
  syncQuestionStatusFromServer,
  resetQuestionStatus
} = usePracticeSession(selectedYear, isLoggedIn)

// 错题本单独维护，避免和普通作答状态耦得过深。
const {
  wrongCollection,
  markWrongCollectionByKey,
  toggleWrongByKey,
  formatCollectionTime,
  syncWrongCollectionFromServer,
  resetWrongCollection
} = useWrongCollection()

// 题库数据层负责远程拉题、按年份缓存、派生当前列表与抽屉导航数据。
const {
  selectedQuestion,
  allQuestionsWithState,
  wrongGroupedBySubject,
  specialEmptyText,
  drawerIdList,
  refreshAffectedYears
} = useQuestionBoardData({
  years,
  selectedYear,
  selectedQuestionUid,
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
  if (!selectedQuestion.value) return ''
  return selectedOptionFor(selectedQuestion.value)
})

const currentSubmitted = computed(() => {
  if (!selectedQuestion.value) return false
  return submittedFor(selectedQuestion.value)
})

const currentShowAnalysis = computed(() => {
  if (!selectedQuestion.value) return false
  return analysisVisibleFor(selectedQuestion.value)
})

const currentSubjectiveDraft = computed(() => {
  if (!selectedQuestion.value) return ''
  return subjectiveDraftFor(selectedQuestion.value)
})

const currentSubjectiveAnswer = computed(() => {
  if (!selectedQuestion.value) return ''
  return subjectiveAnswerFor(selectedQuestion.value)
})

const currentSubmissionMeta = computed(() => {
  if (!selectedQuestion.value) return null
  return submissionMetaFor(selectedQuestion.value)
})

const workspaceMode = computed(() => {
  if (viewMode.value === 'wrong') return 'wrongBook'
  if (viewMode.value === 'mockExam') return 'mockExam'
  return 'practice'
})

// 抽屉上一题/下一题的导航来源会随上下文切换：
// 题库工作区走专项筛选结果，错题本走错题列表。
const currentDrawerNavList = computed(() => {
  if (workspaceMode.value === 'practice') {
    return specialDrawerEntries.value
  }
  return drawerIdList.value
})

// 把题目交互动作收口，组件层只发事件，不直接碰复杂业务状态。
const {
  navigateQuestionById,
  selectQuestionFromPayload,
  selectWrongQuestionItem,
  applyTag,
  toggleWrongCollection,
  toggleWrongCollectionByYear,
  onSelectOption,
  updateSubjectiveDraft,
  submitAnswer,
  toggleAnalysis
} = useBoardActions({
  selectedTag,
  selectedQuestionUid,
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
  setSubjectiveDraftFor,
  submitForQuestion,
  toggleAnalysisFor,
  questionModeRef: questionMode
})

function handleWorkspaceModeChange(mode) {
  // 整卷模拟和错题本都需要登录；题库暂时直接落到专项视图。
  if ((mode === 'wrongBook' || mode === 'mockExam') && !isLoggedIn.value) {
    openLoginDialog()
    return
  }
  if (mode === 'wrongBook') {
    practiceOpenedFromWrongBook.value = false
    viewMode.value = 'wrong'
    return
  }
  if (mode === 'mockExam') {
    practiceOpenedFromWrongBook.value = false
    viewMode.value = 'mockExam'
    closeDrawer()
    return
  }
  practiceOpenedFromWrongBook.value = false
  viewMode.value = 'special'
}

function handleWrongBookPracticeSelect(question) {
  // 错题本里的“去练习”需要先切回题库工作区，抽屉才能真正以练题模式展开。
  practiceOpenedFromWrongBook.value = true
  viewMode.value = 'special'
  selectWrongQuestionItem(question)
}

function findAdjacentWrongBookTarget(question) {
  if (!question || workspaceMode.value !== 'wrongBook') return null

  const currentKey = getQuestionKey(question, selectedYear.value)
  const normalizedEntries = currentDrawerNavList.value.map((entry) => buildQuestionNavEntry(entry, selectedYear.value))
  const currentIndex = normalizedEntries.findIndex((entry) => getQuestionKey(entry, selectedYear.value) === currentKey)
  if (currentIndex < 0) return null

  return normalizedEntries[currentIndex + 1] || normalizedEntries[currentIndex - 1] || null
}

async function handleDrawerWrongToggle() {
  if (!selectedQuestion.value) return

  // 在错题本场景里取消收录后，抽屉尽量自动跳到相邻题，避免用户被直接踢回空白态。
  const currentQuestion = selectedQuestion.value
  const isCurrentlyCollected = Boolean(wrongCollection[questionKey(currentQuestion)]?.collected)
  const shouldAdvanceAfterRemoval = workspaceMode.value === 'wrongBook' && isCurrentlyCollected
  const shouldReturnToWrongBook = workspaceMode.value === 'practice' && practiceOpenedFromWrongBook.value && isCurrentlyCollected
  const adjacentTarget = shouldAdvanceAfterRemoval ? findAdjacentWrongBookTarget(currentQuestion) : null

  const result = await toggleWrongCollection(currentQuestion)

  if (result?.ok === false) return

  nextTick(() => {
    if (shouldReturnToWrongBook) {
      practiceOpenedFromWrongBook.value = false
      closeDrawer()
      viewMode.value = 'wrong'
      return
    }
    if (!shouldAdvanceAfterRemoval) return
    if (adjacentTarget) {
      navigateQuestionById(adjacentTarget)
      return
    }
    closeDrawer()
  })
}

async function initQuestionYears() {
  // 题库和整卷模拟都依赖年份目录，先拉取可用年份，再交给数据层按年缓存题目。
  try {
    const remoteYears = await fetchQuestionYears()
    years.value = remoteYears
    if (remoteYears.length > 0 && !remoteYears.includes(selectedYear.value)) {
      selectedYear.value = remoteYears[0]
    }
  } catch (error) {
    if (!years.value.length) {
      years.value = []
    }
  }
}

async function syncUserStats() {
  // 累计统计只在登录后拉取，未登录时保持空态，避免出现“游客统计”错觉。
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

async function syncExamStats() {
  if (!isLoggedIn.value) {
    examStats.value = null
    examStatsLoading.value = false
    return
  }

  examStatsLoading.value = true
  try {
    examStats.value = await fetchExamYearlyStats()
  } catch {
    examStats.value = null
  } finally {
    examStatsLoading.value = false
  }
}

function scheduleUserStatsRefresh(delay = 500) {
  // 作答、标签、错题本会在短时间内频繁变化，这里做一个轻量防抖。
  if (!isLoggedIn.value) return
  window.clearTimeout(userStatsRefreshTimer)
  userStatsRefreshTimer = window.setTimeout(() => {
    userStatsRefreshTimer = 0
    syncUserStats()
  }, delay)
}

function handleQuestionBankUpdate({ affectedYears } = {}) {
  initQuestionYears()
  refreshAffectedYears(affectedYears)
}

onMounted(() => {
  // 首屏先初始化年份目录，并监听题库更新事件，让后台发布后前台能刷新缓存。
  initQuestionYears()
  unsubscribeQuestionBankUpdates = subscribeQuestionBankUpdates(handleQuestionBankUpdate)
})

onBeforeUnmount(() => {
  window.clearTimeout(userStatsRefreshTimer)
  unsubscribeQuestionBankUpdates()
})

watch(
  () => isLoggedIn.value,
  (loggedIn) => {
    if (loggedIn) {
      // 登录后统一补齐用户态数据，避免各组件各自拉取造成重复请求和时序混乱。
      syncQuestionStatusFromServer()
      syncWrongCollectionFromServer()
      syncUserStats()
      syncExamStats()
      return
    }
    // 退出登录时回收用户专属状态；如果当前停留在错题本，退回普通练题页。
    if (viewMode.value === 'wrong' || viewMode.value === 'mockExam') {
      viewMode.value = 'special'
    }
    window.clearTimeout(userStatsRefreshTimer)
    resetQuestionStatus()
    resetWrongCollection()
    userStats.value = null
    examStats.value = null
  },
  { immediate: true }
)

watch(
  () => avatarDialogOpen.value,
  (isOpen) => {
    if (isOpen && isLoggedIn.value) {
      syncExamStats()
    }
  }
)

watch(
  [questionStatus, submittedMap, submissionMetaMap, wrongCollection],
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
      :workspace-mode="workspaceMode"
      :is-logged-in="isLoggedIn"
      :user-name="userName"
      :user-avatar="userAvatar"
      @update:workspace-mode="handleWorkspaceModeChange"
      @login-click="openLoginDialog"
      @change-avatar-click="openAvatarDialog"
      @logout-click="logout"
    />

    <main class="main">
      <!-- 累计学习概览只在错题本工作区展示，作为复盘页的顶部摘要。 -->
      <LearningStatsPanel
        v-if="isLoggedIn && workspaceMode === 'wrongBook'"
        :loading="userStatsLoading"
        :stats="userStats"
      />

      <!-- 题库、整卷模拟和错题本是三套主视图；题库暂时直接落到专项视图。 -->
      <SpecialPracticeView
        v-if="workspaceMode === 'practice'"
        :subject-config="subjectConfig"
        :questions="allQuestionsWithState"
        :selected-question-uid="selectedQuestionUid"
        :selected-year="selectedYear"
        :empty-text="specialEmptyText"
        @select="selectQuestionFromPayload"
        @sync-drawer-list="syncSpecialDrawerEntries"
      />

      <MockExamView
        v-else-if="workspaceMode === 'mockExam'"
        :years="years"
        :selected-year="selectedYear"
        :is-logged-in="isLoggedIn"
        @update:selected-year="(nextYear) => (selectedYear = nextYear)"
        @require-login="openLoginDialog"
      />

      <WrongCollectionView
        v-else-if="workspaceMode === 'wrongBook'"
        :groups="wrongGroupedBySubject"
        :selected-year="selectedYear"
        :selected-question-uid="selectedQuestionUid"
        @select="handleWrongBookPracticeSelect"
        @toggle-wrong="toggleWrongCollectionByYear"
      />
    </main>

    <footer class="footer">
      © 2026 408 真题墙 · All rights reserved. 本站内容仅用于学习交流。
    </footer>

    <!-- 抽屉复用同一套组件承载“查看题目 / 作答 / 解析 / 讨论 / 上下题导航”。 -->
    <QuestionDrawer
      :question="selectedQuestion"
      :is-open="workspaceMode === 'practice' && Boolean(selectedQuestion)"
      :mode="questionMode"
      :current-id="selectedQuestion?.id || null"
      :current-question-uid="selectedQuestionUid"
      :current-year="selectedYear"
      :current-user-name="userName"
      :current-user-avatar="userAvatar"
      :id-list="currentDrawerNavList"
      :selected-option="selectedOption"
      :submitted="currentSubmitted"
      :show-analysis="currentShowAnalysis"
      :subjective-draft="currentSubjectiveDraft"
      :subjective-answer="currentSubjectiveAnswer"
      :submission-meta="currentSubmissionMeta"
      :selected-tag="selectedTag"
      :is-logged-in="isLoggedIn"
      :is-wrong-collected="selectedQuestion ? Boolean(wrongCollection[questionKey(selectedQuestion)]?.collected) : false"
      @close="closeDrawer"
      @navigate-id="navigateQuestionById"
      @select-option="onSelectOption"
      @update-subjective-draft="updateSubjectiveDraft"
      @submit-answer="submitAnswer"
      @toggle-analysis="toggleAnalysis"
      @apply-tag="applyTag"
      @toggle-wrong="handleDrawerWrongToggle"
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
      :exam-stats="examStats"
      :exam-stats-loading="examStatsLoading"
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
