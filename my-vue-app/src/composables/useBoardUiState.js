/**
 * useBoardUiState
 * 题板页面 UI 状态管理（年份、筛选、视图模式、抽屉选题）。
 */
import { ref, watch } from 'vue'

export function useBoardUiState(initialYear = 2026) {
  const selectedYear = ref(initialYear)
  const selectedQuestionUid = ref('')
  const selectedTag = ref('未做')
  const viewMode = ref('year')
  const activeFilter = ref('all')
  const skipNextYearReset = ref(false)

  watch(selectedYear, () => {
    if (skipNextYearReset.value) {
      skipNextYearReset.value = false
      return
    }

    selectedQuestionUid.value = ''
    selectedTag.value = '未做'
    if (viewMode.value === 'year') {
      activeFilter.value = 'all'
    }
  })

  function selectQuestion(question, resolveTagByQuestion) {
    if (!question || typeof question !== 'object') return
    selectedQuestionUid.value = String(question.questionUid || '').trim()
    selectedTag.value = resolveTagByQuestion?.(question) || '未做'
  }

  function selectQuestionFromAny(payload, selectQuestionHandler) {
    if (!payload || typeof payload !== 'object') return

    if (payload.year) {
      skipNextYearReset.value = true
      selectedYear.value = payload.year
    }
    selectQuestionHandler(payload)
  }

  function closeDrawer() {
    selectedQuestionUid.value = ''
  }

  function changeStatsFilter(nextFilter) {
    activeFilter.value = activeFilter.value === nextFilter ? 'all' : nextFilter
  }

  function selectWrongQuestion(question, selectQuestionHandler) {
    skipNextYearReset.value = true
    selectedYear.value = question.year
    selectQuestionHandler(question)
  }

  return {
    selectedYear,
    selectedQuestionUid,
    selectedTag,
    viewMode,
    activeFilter,
    selectQuestion,
    selectQuestionFromAny,
    closeDrawer,
    changeStatsFilter,
    selectWrongQuestion
  }
}
