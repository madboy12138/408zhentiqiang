import { computed, ref, watch } from 'vue'
import { useAuth } from '../useAuth'
import { useQuestionBoardSelectors } from '../useQuestionBoardSelectors'
import { useQuestionBankStore } from '../../stores/useQuestionBankStore'
import { useAppShellPracticeBridge } from '../../stores/app-shell/useAppShellPracticeBridge'
import { useAppShellWrongBookBridge } from '../../stores/app-shell/useAppShellWrongBookBridge'

export function useWrongBookPageData(examCode) {
  const auth = useAuth()
  const questionBankStore = useQuestionBankStore()
  const selectedYear = ref(null)
  const selectedQuestionUid = ref('')
  const selectedQuestionYear = ref(null)

  const practiceBridge = useAppShellPracticeBridge({
    selectedYear,
    examCode,
    isLoggedIn: auth.isLoggedIn
  })
  const wrongBookBridge = useAppShellWrongBookBridge({
    examCode,
    isLoggedIn: auth.isLoggedIn
  })
  const wrongQuestionUids = computed(() => {
    return Object.entries(wrongBookBridge.wrongCollection || {})
      .filter(([, meta]) => meta?.collected)
      .map(([key]) => key)
  })
  const wrongQuestionYears = computed(() => {
    const years = questionBankStore.getQuestionsByUidsCached(wrongQuestionUids.value)
      .map((question) => Number(question?.year || 0))
      .filter((year) => Number.isFinite(year) && year > 0)
    return [...new Set(years)]
  })

  const { wrongCollectedQuestions } = useQuestionBoardSelectors({
    years: wrongQuestionYears,
    selectedQuestionUid,
    selectedQuestionYear,
    questionStatus: practiceBridge.questionStatus,
    choiceAnswers: practiceBridge.choiceAnswers,
    submittedMap: practiceBridge.submittedMap,
    wrongCollection: wrongBookBridge.wrongCollection,
    questionKey: practiceBridge.questionKey,
    formatCollectionTime: wrongBookBridge.formatCollectionTime,
    getQuestionsForYear: (year) => questionBankStore.getQuestionsByYearCached(year, String(examCode?.value || ''))
  })

  watch(
    () => auth.isLoggedIn.value,
    async (loggedIn) => {
      if (loggedIn) {
        practiceBridge.syncQuestionStatusFromServer({ allYears: true })
        await wrongBookBridge.syncWrongCollectionFromServer({ preserveOnError: true })
        await questionBankStore.ensureQuestionUids(wrongQuestionUids.value, {
          examCode: String(examCode?.value || '')
        }).catch(() => {})
        return
      }

      practiceBridge.resetQuestionStatus()
      wrongBookBridge.resetWrongCollection()
    },
    { immediate: true }
  )

  watch(
    wrongQuestionUids,
    (uids) => {
      if (!auth.isLoggedIn.value || !uids.length) return
      questionBankStore.ensureQuestionUids(uids, {
        examCode: String(examCode?.value || '')
      }).catch(() => {})
    }
  )

  return {
    auth,
    practiceBridge,
    wrongBookBridge,
    wrongCollectedQuestions
  }
}
