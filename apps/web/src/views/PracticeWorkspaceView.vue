<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ExamWorkspaceCard from '../components/workspace/ExamWorkspaceCard.vue'
import QuestionDrawer from '../components/QuestionDrawer.vue'
import { useAuth } from '../composables/useAuth'
import { useBoardActions } from '../composables/useBoardActions'
import { useBoardUiState } from '../composables/useBoardUiState'
import { useQuestionBankLoader } from '../composables/useQuestionBankLoader'
import { useQuestionBoardSelectors } from '../composables/useQuestionBoardSelectors'
import { getLearningSectionConfig } from '../constants/subjectConfig'
import { buildExamSelectionLocation, normalizeExamCode } from '../router/examRouteContext'
import { resolveExamSwitchSelectionTarget } from '../router/examSwitchRouteContext'
import { normalizePracticeSubject } from '../router/practiceRouteContext'
import { useQuestionBankStore } from '../stores/useQuestionBankStore'
import { useAppShellPracticeBridge } from '../stores/app-shell/useAppShellPracticeBridge'
import { useAppShellWrongBookBridge } from '../stores/app-shell/useAppShellWrongBookBridge'
import SpecialPracticeView from './SpecialPracticeView.vue'
import { buildWorkspaceDisplayCard } from '../utils/examWorkspaceVisuals'

const auth = useAuth()
const route = useRoute()
const router = useRouter()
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
} = useBoardUiState()

const questionMode = ref('review')
const specialDrawerEntries = ref([])
const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
const currentExamCard = computed(() => buildWorkspaceDisplayCard(selectedExamCode.value))
const examCardPrimaryLabel = computed(() => (currentExamCard.value ? '切换考试' : '选择考试'))
const subjectConfig = computed(() => getLearningSectionConfig(selectedExamCode.value))
const selectedSubject = computed(() => normalizePracticeSubject(route.query?.section ?? route.query?.subject, selectedExamCode.value))

const practiceBridge = useAppShellPracticeBridge({
  selectedYear,
  examCode: selectedExamCode,
  isLoggedIn: auth.isLoggedIn
})
const wrongBookBridge = useAppShellWrongBookBridge({
  examCode: selectedExamCode,
  isLoggedIn: auth.isLoggedIn
})

const {
  selectedQuestion,
  allQuestionsWithState,
  specialEmptyText: selectorEmptyText
} = useQuestionBoardSelectors({
  years: questionBankStore.years,
  selectedQuestionUid,
  selectedQuestionYear,
  questionStatus: practiceBridge.questionStatus,
  choiceAnswers: practiceBridge.choiceAnswers,
  submittedMap: practiceBridge.submittedMap,
  wrongCollection: wrongBookBridge.wrongCollection,
  questionKey: practiceBridge.questionKey,
  formatCollectionTime: wrongBookBridge.formatCollectionTime,
  getQuestionsForYear: (year) => questionBankStore.getQuestionsByYearCached(year, selectedExamCode.value)
})

useQuestionBankLoader({
  questionBankStore,
  selectedYear,
  selectedExamCode,
  selectedSubject,
  ensureSelectedYear: false,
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
const currentSubmissionSyncState = computed(() => {
  if (!selectedQuestion.value) return 'idle'
  return practiceBridge.submissionSyncStateFor(selectedQuestion.value)
})
const currentSubmissionSyncError = computed(() => {
  if (!selectedQuestion.value) return ''
  return practiceBridge.submissionSyncErrorFor(selectedQuestion.value)
})
const specialEmptyText = computed(() => {
  const requestKey = `${selectedExamCode.value}::${selectedSubject.value}`
  const state = questionBankStore.requestStateBySubject[requestKey]
  if (state === 'loading' || questionBankStore.loading.value) return '正在加载当前学科题目...'
  if (state === 'failed') {
    return questionBankStore.requestErrorBySubject[requestKey] || '当前学科题目加载失败，请稍后重试。'
  }
  return selectorEmptyText.value
})

watch(
  () => auth.isLoggedIn.value,
  (loggedIn) => {
    if (loggedIn) {
      practiceBridge.syncQuestionStatusFromServer({ allYears: true })
      wrongBookBridge.syncWrongCollectionFromServer({ preserveOnError: true })
      return
    }

    closeDrawer()
    practiceBridge.resetQuestionStatus({ examCode: selectedExamCode.value })
    wrongBookBridge.resetWrongCollection()
  },
  { immediate: true }
)

function syncSpecialDrawerEntries(entries) {
  specialDrawerEntries.value = Array.isArray(entries) ? entries : []
}

async function handleDrawerWrongToggle() {
  if (!selectedQuestion.value) return
  await boardActions.toggleWrongCollection(selectedQuestion.value)
}

function handleRetrySubmit() {
  if (!selectedQuestion.value) return
  practiceBridge.retrySubmissionForQuestion(selectedQuestion.value)
}

function handleChangeExam() {
  router.push(buildExamSelectionLocation(resolveExamSwitchSelectionTarget(route)))
}
</script>

<template>
  <section class="practice-workspace">
    <ExamWorkspaceCard
      variant="context"
      :card="currentExamCard"
      :primary-label="examCardPrimaryLabel"
      @primary="handleChangeExam"
    />

    <SpecialPracticeView
      :subject-config="subjectConfig"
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
      :submission-sync-state="currentSubmissionSyncState"
      :submission-sync-error="currentSubmissionSyncError"
      :selected-tag="selectedTag"
      :is-logged-in="isLoggedIn"
      :is-wrong-collected="selectedQuestion ? Boolean(wrongBookBridge.wrongCollection[practiceBridge.questionKey(selectedQuestion)]?.collected) : false"
      :wrong-book-saving="selectedQuestion ? Boolean(wrongBookBridge.wrongCollectionSavingByKey[practiceBridge.questionKey(selectedQuestion)]) : false"
      :wrong-book-error="wrongBookBridge.wrongCollectionErrorText.value"
      @close="closeDrawer"
      @navigate-id="boardActions.navigateQuestionById"
      @select-option="boardActions.onSelectOption"
      @update-subjective-draft="boardActions.updateSubjectiveDraft"
      @submit-answer="boardActions.submitAnswer"
      @retry-submit="handleRetrySubmit"
      @toggle-analysis="boardActions.toggleAnalysis"
      @toggle-wrong="handleDrawerWrongToggle"
      @require-login="auth.openLoginDialog"
    />
  </section>
</template>

<style scoped>
.practice-workspace {
  display: grid;
  gap: 1rem;
}
</style>
