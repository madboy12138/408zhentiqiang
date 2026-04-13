import { computed, ref } from 'vue'
import { fetchExamSessionReview } from '../repositories/examRepository'

let examReviewStore

function createExamReviewStore() {
  // 复盘 store 只维护当前会话的复盘快照和题目选中状态，
  // 不把页面路由参数或错题本动作再混进来。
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
    // 当前选中题失效时自动回退到第一题，保证 scope 切换后面板仍有内容可显示。
    return reviewItems.value.find((item) => item.questionUid === selectedQuestionUid.value) || reviewItems.value[0]
  })

  async function load({ sessionId, examCode = '', scope = 'reviewable', onLoad } = {}) {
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
      // onLoad 允许视图在复盘数据加载前并行执行额外副作用，
      // 比如同步错题本或准备页面上下文。
      const sideEffects = typeof onLoad === 'function' ? [Promise.resolve(onLoad())] : []
      const [reviewResult] = await Promise.all([
        fetchExamSessionReview(currentSessionId, examCode, scope),
        ...sideEffects
      ])

      reviewPayload.value = reviewResult
      const nextSelectedUid = selectedQuestionUid.value
      const items = Array.isArray(reviewResult?.items) ? reviewResult.items : []
      // 尽量保留用户当前查看的题；只有切 scope 后该题消失时才回退到第一题。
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
