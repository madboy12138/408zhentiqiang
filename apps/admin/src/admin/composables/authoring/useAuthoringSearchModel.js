import { computed, reactive, ref } from 'vue'
import { getSectionOptions } from '../../utils/examConfig'
import {
  getExistingQuestionDraft,
  searchExistingQuestions
} from '../../../repositories/adminAuthoringRepository'

function createEmptyRelationSummary() {
  return {
    commentCount: 0,
    tagCount: 0,
    wrongBookCount: 0,
    submissionCount: 0
  }
}

function syncStatusTone(status) {
  if (status === 'synced') return 'success'
  if (status === 'mismatch') return 'warn'
  return 'info'
}

function formatSyncStatus(status) {
  if (status === 'synced') return '源文件与已发布内容一致'
  if (status === 'mismatch') return '源文件已更新，待发布'
  if (status === 'markdown-only') return '仅保存了源文件'
  if (status === 'database-only') return '仅存在已发布内容'
  return '待确认'
}

export function useAuthoringSearchModel({
  auth,
  activeExamCode,
  hasSelectedExam,
  draftModel,
  clearFeedback,
  setMessage,
  handleAuthFailure,
  onLoadedResponse
}) {
  const filters = reactive({
    year: '',
    questionId: '',
    section: '',
    keyword: ''
  })
  const items = ref([])
  const loadingList = ref(false)
  const loadingExisting = ref(false)

  const searchSectionOptions = computed(() => getSectionOptions(activeExamCode.value))
  const selectedQuestionUid = computed(() => draftModel.selectedQuestionUid)

  function matchesFilters(question) {
    const keyword = String(filters.keyword || '').trim().toLowerCase()
    const normalizedTitle = String(question?.title || '').toLowerCase()
    const normalizedStem = String(question?.stem || '').toLowerCase()
    return (
      (!activeExamCode.value || String(question?.examCode || '') === activeExamCode.value) &&
      (!filters.year || Number(question?.year) === Number(filters.year)) &&
      (!filters.questionId || Number(question?.questionId) === Number(filters.questionId)) &&
      (!filters.section || String(question?.section || '') === String(filters.section)) &&
      (!keyword || normalizedTitle.includes(keyword) || normalizedStem.includes(keyword))
    )
  }

  function buildSearchItemFromResponse(response) {
    if (!response?.question) return null
    return {
      ...response.question,
      targetPath: response.targetPath || '',
      sourceSummary: response.sourceSummary || null,
      relationSummary: response.relationSummary || createEmptyRelationSummary()
    }
  }

  function syncResultItem(response) {
    const nextItem = buildSearchItemFromResponse(response)
    if (!nextItem) return

    const index = items.value.findIndex((item) => item.questionUid === nextItem.questionUid)
    if (index >= 0) {
      items.value.splice(index, 1, nextItem)
      return
    }

    if (matchesFilters(nextItem)) {
      items.value.unshift(nextItem)
    }
  }

  function blockActionWithoutExam() {
    setMessage('error', '请选择考试')
    return false
  }

  async function loadQuestionResults() {
    if (!hasSelectedExam.value) {
      items.value = []
      blockActionWithoutExam()
      return
    }

    loadingList.value = true
    clearFeedback()

    try {
      const response = await searchExistingQuestions(
        {
          examCode: activeExamCode.value,
          ...filters
        },
        auth.accessToken.value
      )
      items.value = Array.isArray(response?.items) ? response.items : []
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '题目检索失败，请稍后重试')
    } finally {
      loadingList.value = false
    }
  }

  async function loadExistingByUid(questionUid) {
    if (!questionUid) return
    if (!hasSelectedExam.value) {
      blockActionWithoutExam()
      return
    }

    clearFeedback()
    loadingExisting.value = true

    try {
      const response = await getExistingQuestionDraft(questionUid, auth.accessToken.value)
      onLoadedResponse?.(response)
      setMessage('success', response.message || '题目已载入，可继续编辑。')
      syncResultItem(response)
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '读取题目失败，请稍后重试')
    } finally {
      loadingExisting.value = false
    }
  }

  return reactive({
    activeExamCode,
    hasSelectedExam,
    filters,
    items,
    loadingList,
    loadingExisting,
    searchSectionOptions,
    selectedQuestionUid,
    syncStatusTone,
    formatSyncStatus,
    loadQuestionResults,
    loadExistingByUid,
    syncResultItem,
    blockActionWithoutExam
  })
}
