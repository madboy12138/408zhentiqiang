import { computed, onMounted, reactive, ref } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import { emitQuestionBankUpdate } from '../../utils/questionBankSync'
import {
  MAX_CHOICE_OPTIONS,
  optionAlphabet,
  useAdminQuestionDraftForm
} from './useAdminQuestionDraftForm'
import { useAdminQuestionDraftMedia } from './useAdminQuestionDraftMedia'
import { previewQuestionDraft } from '../services/adminAuthoringApi'
import { getAdminQuestionDetail, listAdminQuestions, updateAdminQuestion } from '../services/adminQuestionsApi'
import { buildLocalPreviewResponse } from '../utils/authoringPreview'

export function useAdminQuestionManager(props, emit) {
  // 题库管理器聚焦已有题目的“查找、查看、编辑、迁移”流程，
  // 和录题工作区相比，更强调详情快照和保存后的关联数据反馈。
  const filters = reactive({
    year: '',
    subject: '',
    keyword: ''
  })

  const {
    form,
    options,
    subQuestionText,
    pointIds,
    pointSuggestions,
    choiceOptions,
    availableAnswerKeys,
    subQuestions,
    isChoice,
    ensureAnswerStillValid,
    replaceOptions,
    buildPayload,
    applyQuestionToForm,
    questionTypeLabel,
    subjectLabel
  } = useAdminQuestionDraftForm()

  const originalIdentity = ref({ year: 0, questionId: 0 })
  const selectedQuestionUid = ref('')
  const selectedSummary = ref(null)
  const sourceSummary = ref(null)
  const relationSummary = ref(null)
  const migrationSummary = ref(null)
  const markdownOutput = ref('')
  const targetPath = ref('')
  const preview = ref(null)
  const successText = ref('')
  const errorText = ref('')
  const loadingList = ref(false)
  const loadingDetail = ref(false)
  const saving = ref(false)
  const previewing = ref(false)
  const items = ref([])

  const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()

  const {
    uploadingImage,
    stemTextareaRef,
    analysisTextareaRef,
    rememberStemSelection,
    rememberAnalysisSelection,
    handleOptionPaste,
    handleStemPaste,
    handleAnalysisPaste
  } = useAdminQuestionDraftMedia({
    form,
    getAccessToken: () => props.accessToken,
    onAuthExpired() {
      emit('auth-expired')
    },
    clearFeedback,
    setMessage
  })

  const selectedQuestionLabel = computed(() => {
    if (!selectedSummary.value) return '未选择题目'
    return `${selectedSummary.value.year} · 第 ${selectedSummary.value.questionId} 题`
  })

  const countsLine = computed(() => {
    const meta = relationSummary.value
    if (!meta) return '选择题目后可查看评论、标签、错题和作答数量。'
    return `评论 ${meta.commentCount} · 标签 ${meta.tagCount} · 错题 ${meta.wrongBookCount} · 作答 ${meta.submissionCount}`
  })

  const identityChanged = computed(
    () =>
      Boolean(selectedQuestionUid.value) &&
      (Number(form.year) !== Number(originalIdentity.value.year) ||
        Number(form.questionId) !== Number(originalIdentity.value.questionId))
  )

  function clearFeedback() {
    successText.value = ''
    errorText.value = ''
  }

  function setMessage(type, text) {
    if (type === 'error') {
      errorText.value = text
      successText.value = ''
      return
    }
    successText.value = text
    errorText.value = ''
  }

  function handleAuthFailure(error, fallbackMessage) {
    if (error?.status !== 401 && error?.status !== 403) return false
    emit('auth-expired')
    setMessage('error', error?.message || fallbackMessage)
    return true
  }

  function applyQuestion(question) {
    // 保存前先记录原始 year/questionId，后续才能判断是否发生了题目标识迁移。
    applyQuestionToForm(question)
    originalIdentity.value = {
      year: Number(question.year),
      questionId: Number(question.questionId)
    }
  }

  function formatSourceSummary(summary) {
    if (!summary) return '待确认'
    if (summary.syncStatus === 'synced') return '源文件与已发布内容一致'
    if (summary.syncStatus === 'mismatch') return '源文件已更新，待发布'
    if (summary.syncStatus === 'database-only') return '仅存在已发布内容'
    if (summary.syncStatus === 'markdown-only') return '仅保存了源文件'
    return '待确认'
  }

  async function loadList({ autoSelect = true, preserveFeedback = false } = {}) {
    loadingList.value = true
    if (!preserveFeedback) {
      clearFeedback()
    }

    try {
      const response = await listAdminQuestions(filters, props.accessToken)
      items.value = Array.isArray(response?.items) ? response.items : []

      if (autoSelect && items.value.length > 0) {
        // 列表刷新后尽量保留当前选中题，否则回退到第一条结果。
        const preferredUid =
          items.value.find((item) => item.questionUid === selectedQuestionUid.value)?.questionUid || items.value[0].questionUid
        await loadDetail(preferredUid)
      }

      if (!items.value.length) {
        selectedQuestionUid.value = ''
        selectedSummary.value = null
        sourceSummary.value = null
        relationSummary.value = null
        migrationSummary.value = null
        markdownOutput.value = ''
        targetPath.value = ''
        preview.value = null
      }
    } catch (error) {
      if (handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '题库列表加载失败，请稍后重试')
    } finally {
      loadingList.value = false
    }
  }

  async function loadDetail(questionUid) {
    if (!questionUid) return
    loadingDetail.value = true
    clearFeedback()

    try {
      // 详情接口除了题目正文，还会返回源文件、关联数据和迁移摘要。
      const response = await getAdminQuestionDetail(questionUid, props.accessToken)
      selectedQuestionUid.value = questionUid
      selectedSummary.value = response.question
      sourceSummary.value = response.sourceSummary || null
      relationSummary.value = response.relationSummary || null
      migrationSummary.value = null
      markdownOutput.value = response.markdown || ''
      targetPath.value = response.targetPath || ''
      preview.value = response
      applyQuestion(response.question)
    } catch (error) {
      if (handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '题目详情加载失败，请稍后重试')
    } finally {
      loadingDetail.value = false
    }
  }

  async function runPreview() {
    previewing.value = true
    clearFeedback()

    try {
      // 编辑已有题目时也允许先看预览，再决定是否真正保存。
      const response = await previewQuestionDraft(buildPayload(), props.accessToken)
      preview.value = response
      markdownOutput.value = response.markdown || ''
      targetPath.value = response.targetPath || ''
      setMessage('success', response.message || '预览已更新')
    } catch (error) {
      if (handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      try {
        // 与录题工作区一致，管理端编辑也支持本地快速预览兜底。
        const localPreview = buildLocalPreviewResponse(buildPayload())
        preview.value = localPreview
        markdownOutput.value = localPreview.markdown || ''
        targetPath.value = localPreview.targetPath || ''
        setMessage('success', localPreview.message || '已切换为快速预览')
      } catch (localError) {
        setMessage('error', localError?.message || error?.message || '题目预览失败，请检查字段')
      }
    } finally {
      previewing.value = false
    }
  }

  async function saveChanges() {
    if (!selectedQuestionUid.value) return
    saving.value = true
    clearFeedback()

    try {
      const previousYear = Number(originalIdentity.value.year)
      const response = await updateAdminQuestion(selectedQuestionUid.value, buildPayload(), props.accessToken)
      selectedSummary.value = response.question
      sourceSummary.value = response.sourceSummary || null
      relationSummary.value = response.relationSummary || null
      migrationSummary.value = response.migrationSummary || null
      markdownOutput.value = response.markdown || ''
      targetPath.value = response.targetPath || ''
      preview.value = response

      // 保存后广播受影响年份，让题库缓存和其他工作区能及时刷新。
      emitQuestionBankUpdate({
        affectedYears: [previousYear, Number(response?.question?.year)],
        questionUid: response?.question?.questionUid || selectedQuestionUid.value,
        reason: 'admin-question-update'
      })

      applyQuestion(response.question)
      setMessage('success', response.message || '题目已保存')
      await loadList({ autoSelect: false, preserveFeedback: true })
    } catch (error) {
      if (handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '题目保存失败，请稍后重试')
    } finally {
      saving.value = false
    }
  }

  function togglePoint(pointId) {
    const nextSet = new Set(pointIds.value)
    if (nextSet.has(pointId)) nextSet.delete(pointId)
    else nextSet.add(pointId)
    form.pointIdsText = Array.from(nextSet).join(', ')
  }

  function addOption() {
    if (options.length >= MAX_CHOICE_OPTIONS) return
    options.push({ key: optionAlphabet[options.length], text: '' })
    ensureAnswerStillValid()
  }

  function removeOption(index) {
    if (options.length <= 2) return
    const next = options.filter((_, itemIndex) => itemIndex !== index).map((item) => ({ text: item.text }))
    replaceOptions(next, Math.max(next.length, 2))
  }

  onMounted(async () => {
    await ensureMarkdownRuntime()
    await loadList()
  })

  return {
    MAX_CHOICE_OPTIONS,
    filters,
    form,
    options,
    subQuestionText,
    originalIdentity,
    selectedQuestionUid,
    selectedSummary,
    sourceSummary,
    relationSummary,
    migrationSummary,
    markdownOutput,
    targetPath,
    preview,
    successText,
    errorText,
    uploadingImage,
    stemTextareaRef,
    analysisTextareaRef,
    loadingList,
    loadingDetail,
    saving,
    previewing,
    items,
    renderMarkdown,
    pointIds,
    pointSuggestions,
    choiceOptions,
    availableAnswerKeys,
    subQuestions,
    isChoice,
    selectedQuestionLabel,
    countsLine,
    identityChanged,
    formatSourceSummary,
    questionTypeLabel,
    subjectLabel,
    loadList,
    loadDetail,
    runPreview,
    saveChanges,
    togglePoint,
    addOption,
    removeOption,
    rememberStemSelection,
    rememberAnalysisSelection,
    handleOptionPaste,
    handleStemPaste,
    handleAnalysisPaste
  }
}
