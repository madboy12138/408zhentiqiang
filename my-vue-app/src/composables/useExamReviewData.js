import { computed, ref, unref } from 'vue'
import { fetchExamSessionReview } from '../services/examApi'

export function useExamReviewData({ sessionId, scope, onLoad } = {}) {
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
  const reviewScopeLabel = computed(() => {
    const currentScope = unref(scope)
    if (currentScope === 'all') return '全卷解析'
    if (currentScope === 'wrong_only') return '仅错题解析'
    return '待复盘题'
  })

  const selectedItem = computed(() => {
    if (!reviewItems.value.length) return null
    return reviewItems.value.find((item) => item.questionUid === selectedQuestionUid.value) || reviewItems.value[0]
  })

  async function loadReview() {
    const currentSessionId = Number(unref(sessionId) || 0)
    if (!currentSessionId) {
      errorText.value = ''
      reviewPayload.value = null
      selectedQuestionUid.value = ''
      return
    }

    loading.value = true
    errorText.value = ''

    try {
      const sideEffects = typeof onLoad === 'function' ? [Promise.resolve(onLoad())] : []
      const [reviewResult] = await Promise.all([
        fetchExamSessionReview(currentSessionId, unref(scope) || 'reviewable'),
        ...sideEffects
      ])

      reviewPayload.value = reviewResult
      const nextSelectedUid = selectedQuestionUid.value
      const items = Array.isArray(reviewResult?.items) ? reviewResult.items : []
      const hasSelected = items.some((item) => item.questionUid === nextSelectedUid)
      selectedQuestionUid.value = hasSelected ? nextSelectedUid : items[0]?.questionUid || ''
    } catch (error) {
      errorText.value = error?.message || '加载考试复盘失败，请稍后重试'
      reviewPayload.value = null
      selectedQuestionUid.value = ''
    } finally {
      loading.value = false
    }
  }

  function selectItem(questionUid) {
    selectedQuestionUid.value = questionUid || ''
  }

  return {
    loading,
    errorText,
    reviewPayload,
    selectedQuestionUid,
    summary,
    reviewItems,
    reviewScopeLabel,
    selectedItem,
    loadReview,
    selectItem
  }
}
