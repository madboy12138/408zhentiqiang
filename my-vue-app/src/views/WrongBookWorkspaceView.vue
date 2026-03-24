<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import QuestionDrawer from '../components/QuestionDrawer.vue'
import { useAuth } from '../composables/useAuth'
import { useBoardActions } from '../composables/useBoardActions'
import { useBoardUiState } from '../composables/useBoardUiState'
import { useQuestionBankLoader } from '../composables/useQuestionBankLoader'
import { useQuestionBoardSelectors } from '../composables/useQuestionBoardSelectors'
import { learningSubjectConfig } from '../constants/subjectConfig'
import { useQuestionBankStore } from '../stores/useQuestionBankStore'
import { useAppShellPracticeBridge } from '../stores/app-shell/useAppShellPracticeBridge'
import { useAppShellWrongBookBridge } from '../stores/app-shell/useAppShellWrongBookBridge'
import { buildQuestionNavEntry, getQuestionKey } from '../utils/questionIdentity'
import WrongCollectionView from './WrongCollectionView.vue'

const auth = useAuth()
const questionBankStore = useQuestionBankStore()
const {
  selectedYear,
  selectedQuestionUid,
  selectedQuestionYear,
  selectedTag,
  drawerSourceWorkspace,
  selectQuestion,
  selectQuestionFromAny,
  closeDrawer,
  selectWrongQuestion
} = useBoardUiState(2026)

const questionMode = ref('practice')

// 错题本工作区仍复用练习态 store，只是在导航和回放语义上多了一层错题本约束。
const practiceBridge = useAppShellPracticeBridge({
  selectedYear,
  isLoggedIn: auth.isLoggedIn
})
const wrongBookBridge = useAppShellWrongBookBridge({
  isLoggedIn: auth.isLoggedIn
})

const {
  selectedQuestion,
  wrongGroupedBySubject,
  drawerIdList
} = useQuestionBoardSelectors({
  years: questionBankStore.years,
  selectedQuestionUid,
  selectedQuestionYear,
  subjectConfig: learningSubjectConfig,
  questionStatus: practiceBridge.questionStatus,
  choiceAnswers: practiceBridge.choiceAnswers,
  submittedMap: practiceBridge.submittedMap,
  wrongCollection: wrongBookBridge.wrongCollection,
  questionKey: practiceBridge.questionKey,
  formatCollectionTime: wrongBookBridge.formatCollectionTime,
  getQuestionsForYear: questionBankStore.getQuestionsByYearCached
})

const wrongBookReplaySubmittedByKey = reactive({})

useQuestionBankLoader({
  questionBankStore,
  selectedYear,
  refreshAffectedYears: questionBankStore.refreshAffectedYears
})

const boardActions = useBoardActions({
  selectedTag,
  selectedQuestionUid,
  selectedQuestion,
  drawerSourceWorkspaceRef: drawerSourceWorkspace,
  isLoggedInRef: auth.isLoggedIn,
  onRequireLogin: auth.openLoginDialog,
  questionStatus: practiceBridge.questionStatus,
  questionKey: practiceBridge.questionKey,
  selectQuestion,
  selectQuestionFromAny,
  selectWrongQuestion,
  markWrongCollectionByKey: wrongBookBridge.markWrongCollectionByKey,
  toggleWrongByKey: wrongBookBridge.toggleWrongByKey,
  setChoiceFor: practiceBridge.setChoiceFor,
  setSubjectiveDraftFor: practiceBridge.setSubjectiveDraftFor,
  submitForQuestion: practiceBridge.submitForQuestion,
  toggleAnalysisFor: practiceBridge.toggleAnalysisFor,
  questionModeRef: questionMode
})

const selectedOption = computed(() => {
  if (!selectedQuestion.value) return ''
  return practiceBridge.selectedOptionFor(selectedQuestion.value)
})
const selectedQuestionKey = computed(() => {
  if (!selectedQuestion.value) return ''
  return practiceBridge.questionKey(selectedQuestion.value)
})
const currentUserName = computed(() => auth.userName.value)
const currentUserAvatar = computed(() => auth.userAvatar.value)
const isLoggedIn = computed(() => auth.isLoggedIn.value)
const isWrongBookReplayPending = computed(() => {
  if (!selectedQuestion.value) return false
  if (drawerSourceWorkspace.value !== 'wrongBook') return false
  return wrongBookReplaySubmittedByKey[selectedQuestionKey.value] !== true
})
const currentSubmitted = computed(() => {
  if (!selectedQuestion.value) return false
  if (isWrongBookReplayPending.value) return false
  return practiceBridge.submittedFor(selectedQuestion.value)
})
const currentShowAnalysis = computed(() => {
  if (!selectedQuestion.value) return false
  if (isWrongBookReplayPending.value) return false
  return practiceBridge.analysisVisibleFor(selectedQuestion.value)
})
const currentSubjectiveDraft = computed(() => {
  if (!selectedQuestion.value) return ''
  return practiceBridge.subjectiveDraftFor(selectedQuestion.value)
})
const currentSubjectiveAnswer = computed(() => {
  if (!selectedQuestion.value) return ''
  return practiceBridge.subjectiveAnswerFor(selectedQuestion.value)
})
const currentSubmissionMeta = computed(() => {
  if (!selectedQuestion.value) return null
  return practiceBridge.submissionMetaFor(selectedQuestion.value)
})

watch(
  () => auth.isLoggedIn.value,
  (loggedIn) => {
    if (loggedIn) {
      practiceBridge.syncQuestionStatusFromServer()
      wrongBookBridge.syncWrongCollectionFromServer({ preserveOnError: true })
      return
    }

    closeDrawer()
    practiceBridge.resetQuestionStatus()
    wrongBookBridge.resetWrongCollection()
  },
  { immediate: true }
)

watch(
  () => [selectedQuestionKey.value, drawerSourceWorkspace.value],
  ([nextKey, sourceWorkspace]) => {
    if (!nextKey) return
    if (sourceWorkspace !== 'wrongBook') return
    // 从错题列表打开题目时，先把“已提交”标记清空，等用户在错题本里真正作答后再回放。
    wrongBookReplaySubmittedByKey[nextKey] = false
  }
)

function findAdjacentWrongBookTarget(question) {
  if (!question || drawerSourceWorkspace.value !== 'wrongBook') return null

  const currentKey = getQuestionKey(question, selectedQuestionYear.value || selectedYear.value)
  const normalizedEntries = drawerIdList.value.map((entry) =>
    buildQuestionNavEntry(entry, selectedQuestionYear.value || selectedYear.value)
  )
  const currentIndex = normalizedEntries.findIndex(
    (entry) => getQuestionKey(entry, selectedQuestionYear.value || selectedYear.value) === currentKey
  )
  if (currentIndex < 0) return null

  return normalizedEntries[currentIndex + 1] || normalizedEntries[currentIndex - 1] || null
}

function handleWrongBookPracticeSelect(question) {
  boardActions.selectWrongQuestionItem(question)
}

async function handleDrawerWrongToggle() {
  if (!selectedQuestion.value) return

  const currentQuestion = selectedQuestion.value
  const isCurrentlyCollected = Boolean(
    wrongBookBridge.wrongCollection[practiceBridge.questionKey(currentQuestion)]?.collected
  )
  const adjacentTarget = isCurrentlyCollected ? findAdjacentWrongBookTarget(currentQuestion) : null
  const result = await boardActions.toggleWrongCollection(currentQuestion)
  if (result?.ok === false) return

  nextTick(() => {
    // 从错题本移除当前题后，优先跳到相邻错题；没有剩余项时再关闭抽屉。
    if (adjacentTarget) {
      boardActions.navigateQuestionById(adjacentTarget)
      return
    }
    closeDrawer()
  })
}

async function handleWrongBookToggleFromList(question) {
  const isCurrentSelection =
    selectedQuestionUid.value === question.questionUid &&
    Number(selectedQuestionYear.value || 0) === Number(question.year || 0)

  const result = await boardActions.toggleWrongCollectionByYear(question)
  if (result?.ok === false || !isCurrentSelection) return

  nextTick(() => {
    closeDrawer()
  })
}

function handleDrawerSubmitAnswer(payload) {
  boardActions.submitAnswer(payload)
  if (selectedQuestionKey.value && drawerSourceWorkspace.value === 'wrongBook') {
    // 错题本里的“最近一次作答”只在用户本次重新提交后才显示，避免误把旧记录当作当前反馈。
    wrongBookReplaySubmittedByKey[selectedQuestionKey.value] = true
  }
}
</script>

<template>
  <section class="wrong-book-workspace">
    <WrongCollectionView
      :groups="wrongGroupedBySubject"
      :active-question-year="selectedQuestionYear"
      :selected-question-uid="selectedQuestionUid"
      @select="handleWrongBookPracticeSelect"
      @toggle-wrong="handleWrongBookToggleFromList"
    />

    <QuestionDrawer
      :question="selectedQuestion"
      :is-open="Boolean(selectedQuestion)"
      :mode="questionMode"
      :current-id="selectedQuestion?.id || null"
      :current-question-uid="selectedQuestionUid"
      :current-year="selectedQuestionYear"
      :current-user-name="currentUserName"
      :current-user-avatar="currentUserAvatar"
      :id-list="drawerIdList"
      :selected-option="selectedOption"
      :submitted="currentSubmitted"
      :show-analysis="currentShowAnalysis"
      :subjective-draft="currentSubjectiveDraft"
      :subjective-answer="currentSubjectiveAnswer"
      :submission-meta="currentSubmissionMeta"
      :selected-tag="selectedTag"
      :is-logged-in="isLoggedIn"
      :is-wrong-collected="selectedQuestion ? Boolean(wrongBookBridge.wrongCollection[practiceBridge.questionKey(selectedQuestion)]?.collected) : false"
      @close="closeDrawer"
      @navigate-id="boardActions.navigateQuestionById"
      @select-option="boardActions.onSelectOption"
      @update-subjective-draft="boardActions.updateSubjectiveDraft"
      @submit-answer="handleDrawerSubmitAnswer"
      @toggle-analysis="boardActions.toggleAnalysis"
      @toggle-wrong="handleDrawerWrongToggle"
      @require-login="auth.openLoginDialog"
    />
  </section>
</template>

<style scoped>
.wrong-book-workspace {
  display: grid;
}
</style>
