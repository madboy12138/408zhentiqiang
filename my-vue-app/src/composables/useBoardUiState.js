/**
 * useBoardUiState
 * 题板页面 UI 状态管理（年份、筛选、视图模式、抽屉选题）。
 */
import { ref, watch } from 'vue'

export function useBoardUiState(initialYear = 2026) {
  const selectedYear = ref(initialYear)
  const selectedQuestionUid = ref('')
  const selectedQuestionYear = ref(null)
  const selectedTag = ref('unanswered')
  const viewMode = ref('special')
  const drawerSourceWorkspace = ref('')
  const skipNextYearReset = ref(false)

  watch(selectedYear, () => {
    if (skipNextYearReset.value) {
      skipNextYearReset.value = false
      return
    }

    closeDrawer()
  })

  function selectQuestion(question, resolveTagByQuestion, options = {}) {
    if (!question || typeof question !== 'object') return
    const { sourceWorkspace = drawerSourceWorkspace.value || 'practice' } = options
    const nextYear = Number(question.year ?? selectedYear.value ?? 0)
    selectedQuestionUid.value = String(question.questionUid || '').trim()
    selectedQuestionYear.value = Number.isFinite(nextYear) && nextYear > 0 ? nextYear : null
    selectedTag.value = resolveTagByQuestion?.(question) || 'unanswered'
    drawerSourceWorkspace.value = sourceWorkspace
  }

  function selectQuestionFromAny(payload, selectQuestionHandler, options = {}) {
    if (!payload || typeof payload !== 'object') return
    const { syncSelectedYear = true } = options

    if (syncSelectedYear && payload.year) {
      skipNextYearReset.value = true
      selectedYear.value = payload.year
    }
    selectQuestionHandler(payload, options)
  }

  function closeDrawer() {
    selectedQuestionUid.value = ''
    selectedQuestionYear.value = null
    selectedTag.value = 'unanswered'
    drawerSourceWorkspace.value = ''
  }

  function selectWrongQuestion(question, selectQuestionHandler, options = {}) {
    selectQuestionHandler(question, {
      sourceWorkspace: 'wrongBook',
      syncSelectedYear: false,
      ...options
    })
  }

  return {
    selectedYear,
    selectedQuestionUid,
    selectedQuestionYear,
    selectedTag,
    viewMode,
    drawerSourceWorkspace,
    selectQuestion,
    selectQuestionFromAny,
    closeDrawer,
    selectWrongQuestion
  }
}
