import { onBeforeUnmount, onMounted, watch } from 'vue'
import { subscribeQuestionBankUpdates } from '../utils/questionBankSync'

export function useQuestionBankLoader({
  questionBankStore,
  selectedYear,
  refreshAffectedYears
} = {}) {
  let unsubscribe = () => {}

  async function initQuestionYears() {
    try {
      await questionBankStore?.initYears?.(selectedYear)
    } catch {
      // Keep cached years on initialization failure.
    }
  }

  async function ensureVisibleYear(year) {
    try {
      await questionBankStore?.ensureYear?.(year)
    } catch {
      // Preserve current snapshot on transient fetch failure.
    }
  }

  async function ensureAllKnownYears() {
    const years = Array.isArray(questionBankStore?.years?.value)
      ? questionBankStore.years.value
      : []

    for (const year of years) {
      await ensureVisibleYear(year)
    }
  }

  function handleQuestionBankUpdate({ affectedYears } = {}) {
    initQuestionYears()
    refreshAffectedYears?.(affectedYears)
  }

  onMounted(() => {
    initQuestionYears()
    unsubscribe = subscribeQuestionBankUpdates(handleQuestionBankUpdate)
  })

  onBeforeUnmount(() => {
    unsubscribe()
  })

  watch(
    () => Number(selectedYear?.value || 0),
    (year) => {
      if (!year) return
      ensureVisibleYear(year)
    },
    { immediate: true }
  )

  watch(
    () => questionBankStore?.years?.value?.slice?.() || [],
    () => {
      ensureAllKnownYears()
    },
    { immediate: true }
  )

  return {
    initQuestionYears,
    ensureVisibleYear,
    ensureAllKnownYears
  }
}
