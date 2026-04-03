import { ref, watch } from 'vue'
import { useAuth } from '../useAuth'
import { useQuestionBankLoader } from '../useQuestionBankLoader'
import { useQuestionBoardSelectors } from '../useQuestionBoardSelectors'
import { learningSubjectConfig } from '../../constants/subjectConfig'
import { useQuestionBankStore } from '../../stores/useQuestionBankStore'
import { useAppShellPracticeBridge } from '../../stores/app-shell/useAppShellPracticeBridge'
import { useAppShellWrongBookBridge } from '../../stores/app-shell/useAppShellWrongBookBridge'

export function useWrongBookPageData() {
  const auth = useAuth()
  const questionBankStore = useQuestionBankStore()
  const selectedYear = ref(2026)
  const selectedQuestionUid = ref('')
  const selectedQuestionYear = ref(null)

  const practiceBridge = useAppShellPracticeBridge({
    selectedYear,
    isLoggedIn: auth.isLoggedIn
  })
  const wrongBookBridge = useAppShellWrongBookBridge({
    isLoggedIn: auth.isLoggedIn
  })

  const { wrongCollectedQuestions } = useQuestionBoardSelectors({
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

  watch(
    () => auth.isLoggedIn.value,
    (loggedIn) => {
      if (loggedIn) {
        practiceBridge.syncQuestionStatusFromServer({ allYears: true })
        wrongBookBridge.syncWrongCollectionFromServer({ preserveOnError: true })
        return
      }

      practiceBridge.resetQuestionStatus()
      wrongBookBridge.resetWrongCollection()
    },
    { immediate: true }
  )

  return {
    auth,
    practiceBridge,
    wrongBookBridge,
    wrongCollectedQuestions
  }
}
