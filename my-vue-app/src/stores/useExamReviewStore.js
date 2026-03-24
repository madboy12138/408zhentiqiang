import { computed, ref } from 'vue'
import { fetchExamSessionReview } from '../repositories/examRepository'

let examReviewStore

function createExamReviewStore() {
  const loading = ref(false)
  const errorText = ref('')
  const reviewPayload = ref(null)
  const selectedQuestionUid = ref('')

  const summary = computed(() => {
    return (
      reviewPayload.value?.summary || {
        totalReviewItems: 0
      }
    )
  })

  const reviewItems = computed(() => reviewPayload.value?.items || [])
  const selectedItem = computed(() => {
    if (!reviewItems.value.length) return null
    return reviewItems.value.find((item) => item.questionUid === selectedQuestionUid.value) || reviewItems.value[0]
  })

  async function load({ sessionId, scope = 'reviewable', onLoad } = {}) {
    const currentSessionId = Number(sessionId || 0)
    if (!currentSessionId) {
      errorText.value = ''
      reviewPayload.value = null
      selectedQuestionUid.value = ''
      return null
    }

    loading.value = true
    errorText.value = ''

    try {
      const sideEffects = typeof onLoad === 'function' ? [Promise.resolve(onLoad())] : []
      const [reviewResult] = await Promise.all([
        fetchExamSessionReview(currentSessionId, scope),
        ...sideEffects
      ])

      reviewPayload.value = reviewResult
      const nextSelectedUid = selectedQuestionUid.value
      const items = Array.isArray(reviewResult?.items) ? reviewResult.items : []
      const hasSelected = items.some((item) => item.questionUid === nextSelectedUid)
      selectedQuestionUid.value = hasSelected ? nextSelectedUid : items[0]?.questionUid || ''
      return reviewResult
    } catch (error) {
      errorText.value = error?.message || '加载考试复盘失败，请稍后重试'
      reviewPayload.value = null
      selectedQuestionUid.value = ''
      throw error
    } finally {
      loading.value = false
    }
  }

  function selectItem(questionUid) {
    selectedQuestionUid.value = questionUid || ''
  }

  function reset() {
    errorText.value = ''
    reviewPayload.value = null
    selectedQuestionUid.value = ''
  }

  return {
    loading,
    errorText,
    reviewPayload,
    selectedQuestionUid,
    summary,
    reviewItems,
    selectedItem,
    load,
    selectItem,
    reset
  }
}

export function useExamReviewStore() {
  if (!examReviewStore) {
    examReviewStore = createExamReviewStore()
  }

  return examReviewStore
}
