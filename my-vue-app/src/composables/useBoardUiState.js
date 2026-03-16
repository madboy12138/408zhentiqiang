/**
 * useBoardUiState
 * 题板页面 UI 状态管理（年份、筛选、视图模式、抽屉选题）。
 */
import { ref, watch } from 'vue'

export function useBoardUiState(initialYear = 2026) {
  const selectedYear = ref(initialYear)
  const selectedQuestionId = ref(null)
  const selectedTag = ref('未做')
  const viewMode = ref('year')
  const activeFilter = ref('all')
  const filterMode = ref('highlight')
  const skipNextYearReset = ref(false)

  watch(selectedYear, () => {
    if (skipNextYearReset.value) {
      skipNextYearReset.value = false
      return
    }

    selectedQuestionId.value = null
    selectedTag.value = '未做'
    if (viewMode.value === 'year') {
      activeFilter.value = 'all'
      filterMode.value = 'highlight'
    }
  })

  function selectQuestion(id, resolveTagById) {
    selectedQuestionId.value = id
    selectedTag.value = resolveTagById?.(id) || '未做'
  }

  function selectQuestionFromAny(payload, selectQuestionHandler) {
    if (typeof payload === 'number') {
      selectQuestionHandler(payload)
      return
    }

    if (!payload || typeof payload !== 'object') return

    if (payload.year) {
      skipNextYearReset.value = true
      selectedYear.value = payload.year
    }
    if (typeof payload.id === 'number') {
      selectQuestionHandler(payload.id)
    }
  }

  function closeDrawer() {
    selectedQuestionId.value = null
  }

  function changeStatsFilter(nextFilter) {
    activeFilter.value = activeFilter.value === nextFilter ? 'all' : nextFilter
  }

  function changeFilterMode(nextMode) {
    filterMode.value = nextMode === 'filter' ? 'filter' : 'highlight'
  }

  function selectWrongQuestion(question, selectQuestionHandler) {
    skipNextYearReset.value = true
    selectedYear.value = question.year
    selectQuestionHandler(question.id)
  }

  return {
    selectedYear,
    selectedQuestionId,
    selectedTag,
    viewMode,
    activeFilter,
    filterMode,
    selectQuestion,
    selectQuestionFromAny,
    closeDrawer,
    changeStatsFilter,
    changeFilterMode,
    selectWrongQuestion
  }
}
