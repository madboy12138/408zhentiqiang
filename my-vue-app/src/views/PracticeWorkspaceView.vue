<script setup>
import { computed, ref, watch } from 'vue'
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
import SpecialPracticeView from './SpecialPracticeView.vue'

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

const questionMode = ref('review')
const specialDrawerEntries = ref([])

// 练习工作区通过 bridge 把页面上下文压成统一接口，避免视图直接耦合 store 内部结构。
const practiceBridge = useAppShellPracticeBridge({
  selectedYear,
  isLoggedIn: auth.isLoggedIn
})
const wrongBookBridge = useAppShellWrongBookBridge({
  isLoggedIn: auth.isLoggedIn
})

const {
  selectedQuestion,
  allQuestionsWithState,
  specialEmptyText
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
const currentUserName = computed(() => auth.userName.value)
const currentUserAvatar = computed(() => auth.userAvatar.value)
const isLoggedIn = computed(() => auth.isLoggedIn.value)
const currentSubmitted = computed(() => {
  if (!selectedQuestion.value) return false
  return practiceBridge.submittedFor(selectedQuestion.value)
})
const currentShowAnalysis = computed(() => {
  if (!selectedQuestion.value) return false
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
      // 登录后立即回放服务端状态，这样题板状态、抽屉作答和错题收录能一次对齐。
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

function syncSpecialDrawerEntries(entries) {
  // 专项训练会根据过滤条件动态生成抽屉导航列表，这里只做一次轻量归一。
  specialDrawerEntries.value = Array.isArray(entries) ? entries : []
}

async function handleDrawerWrongToggle() {
  if (!selectedQuestion.value) return
  await boardActions.toggleWrongCollection(selectedQuestion.value)
}
</script>

<template>
  <section class="practice-workspace">
    <SpecialPracticeView
      :subject-config="learningSubjectConfig"
      :questions="allQuestionsWithState"
      :selected-question-uid="selectedQuestionUid"
      :active-question-year="selectedQuestionYear"
      :empty-text="specialEmptyText"
      @select="boardActions.selectQuestionFromPayload"
      @sync-drawer-list="syncSpecialDrawerEntries"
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
      :id-list="specialDrawerEntries"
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
      @submit-answer="boardActions.submitAnswer"
      @toggle-analysis="boardActions.toggleAnalysis"
      @toggle-wrong="handleDrawerWrongToggle"
      @require-login="auth.openLoginDialog"
    />
  </section>
</template>

<style scoped>
.practice-workspace {
  display: grid;
}
</style>
