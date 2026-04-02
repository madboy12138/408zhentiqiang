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
    // 默认情况下切换年份就关闭抽屉，避免抽屉里还挂着上一年份的题。
    // 但某些“从别处跳题并同步年份”的场景会显式跳过这次自动关闭。
    if (skipNextYearReset.value) {
      skipNextYearReset.value = false
      return
    }

    closeDrawer()
  })

  function selectQuestion(question, resolveTagByQuestion, options = {}) {
    if (!question || typeof question !== 'object') return
    const { sourceWorkspace = drawerSourceWorkspace.value || 'practice' } = options
    // 选题时把当前题身份、年份上下文和抽屉来源一起记录下来，
    // 后续导航和返回逻辑都依赖这组 UI 状态。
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
      // 某些入口会先把年份同步到题目所在年份，再打开抽屉；
      // 这里通过 skip 标记避免年份 watch 把刚打开的抽屉立即关掉。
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
    // 错题本工作区选题不应改动主题库当前年份，因此默认关闭 syncSelectedYear。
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
