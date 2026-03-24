import { onBeforeUnmount, onMounted, watch } from 'vue'
import { subscribeQuestionBankUpdates } from '../../utils/questionBankSync'

export function useAppShellLifecycle({
  auth,
  selectedYear,
  viewMode,
  closeDrawer,
  questionBankStore,
  examStatsStore,
  refreshAffectedYears,
  syncQuestionStatusFromServer,
  syncWrongCollectionFromServer,
  resetQuestionStatus,
  resetWrongCollection
} = {}) {
  let unsubscribeQuestionBankUpdates = () => {}

  async function syncExamStats() {
    if (!auth?.isLoggedIn?.value) {
      examStatsStore.reset()
      return
    }

    try {
      await examStatsStore.load()
    } catch {
      // Keep the latest shared stats payload when refresh fails.
    }
  }

  async function initQuestionYears() {
    try {
      await questionBankStore.initYears(selectedYear)
    } catch {
      // Keep current cached years when initialization fails.
    }
  }

  function handleQuestionBankUpdate({ affectedYears } = {}) {
    initQuestionYears()
    refreshAffectedYears(affectedYears)
  }

  onMounted(() => {
    initQuestionYears()
    unsubscribeQuestionBankUpdates = subscribeQuestionBankUpdates(handleQuestionBankUpdate)
  })

  onBeforeUnmount(() => {
    unsubscribeQuestionBankUpdates()
  })

  watch(
    () => auth?.isLoggedIn?.value,
    (loggedIn) => {
      if (loggedIn) {
        syncQuestionStatusFromServer()
        syncWrongCollectionFromServer()
        syncExamStats()
        return
      }

      if (viewMode.value === 'wrong' || viewMode.value === 'mockExam') {
        viewMode.value = 'special'
      }
      closeDrawer()
      resetQuestionStatus()
      resetWrongCollection()
      examStatsStore.reset()
    },
    { immediate: true }
  )

  watch(
    () => auth?.avatarDialogOpen?.value,
    (isOpen) => {
      if (isOpen && auth?.isLoggedIn?.value) {
        syncExamStats()
      }
    }
  )

  return {
    examStats: examStatsStore.statsPayload,
    examStatsLoading: examStatsStore.loading,
    syncExamStats
  }
}
