import { computed, ref, watch } from 'vue'
import { emitQuestionBankUpdate } from '../../utils/questionBankSync'
import { router } from '../../router'
import {
  MAX_CHOICE_OPTIONS,
  createDefaultDraftForm,
  createDefaultOptions,
  optionAlphabet,
  useAdminQuestionDraftForm
} from '../../admin/composables/useAdminQuestionDraftForm'
import { useAdminQuestionDraftMedia } from '../../admin/composables/useAdminQuestionDraftMedia'
import {
  ADMIN_EXAM_OPTIONS,
  getExamName,
  getSectionOptions,
  normalizeExamCode
} from '../../admin/utils/examConfig'
import {
  getAuthoringMetadata,
  generateGradingRubricDraft,
  getExistingQuestionDraft,
  previewQuestionDraft,
  publishQuestionDraft,
  saveQuestionMarkdown,
  searchExistingQuestions,
  uploadQuestionImage
} from '../../repositories/adminAuthoringRepository'
import { useAdminAuthStore } from './useAdminAuthStore'
import {
  buildPublishedRubricFromDraft,
  collectGradingRubricWarnings,
  createEmptyGradingRubric,
  createEmptyGradingRubricDraft,
  hasRubricContent,
  normalizeGradingRubric,
  normalizeGradingRubricDraft
} from '../../admin/utils/gradingRubric'

let adminAuthoringStore = null

function createEmptyRelationSummary() {
  return {
    commentCount: 0,
    tagCount: 0,
    wrongBookCount: 0,
    submissionCount: 0
  }
}

export function useAdminAuthoringStore() {
  if (adminAuthoringStore) return adminAuthoringStore

  const auth = useAdminAuthStore()
  const activeExamCode = computed(() => normalizeExamCode(router.currentRoute.value.query?.exam))
  const hasSelectedExam = computed(() => Boolean(activeExamCode.value))
  const activeExamName = computed(() => getExamName(activeExamCode.value))
  const searchSectionOptions = computed(() => getSectionOptions(activeExamCode.value))
  const questionTypeMetadata = ref([])
  const {
    form,
    options,
    subQuestionText,
    pointIds,
    pointSuggestions,
    selectedPointEntries,
    pointSearchQuery,
    filteredPointSuggestions,
    subQuestions,
    choiceOptions,
    availableAnswerKeys,
    isChoice,
    sectionOptions,
    questionTypeOptions,
    answerTypeOptions,
    ensureAnswerStillValid,
    replaceOptions,
    setExamCode,
    buildPayload,
    applyQuestionToForm,
    setSubQuestionsFromItems,
    questionTypeLabel,
    sectionLabel,
    getAnswerTypeLabel
  } = useAdminQuestionDraftForm({
    includeOverwrite: true,
    examCodeRef: activeExamCode,
    questionTypeMetadataRef: questionTypeMetadata,
    syncExamCodeRef: false
  })

  const filters = ref({
    year: '',
    questionId: '',
    section: '',
    keyword: ''
  })
  const items = ref([])
  const loadingList = ref(false)
  const loadingMetadata = ref(false)
  const loadingExisting = ref(false)
  const loadingAction = ref('')
  const errorText = ref('')
  const successText = ref('')
  const copySuccess = ref('')
  const preview = ref(null)
  const lastPreviewSignature = ref('')
  const generatingRubric = ref(false)
  const gradingRubricDebug = ref(null)
  const gradingRubricReviewWarnings = ref([])

  const previewQuestion = computed(() => preview.value?.question || null)
  const markdownOutput = computed(() => preview.value?.markdown || '')
  const selectedQuestionUid = computed(() => String(form.questionUid || '').trim())
  const identityLocked = computed(() => Boolean(selectedQuestionUid.value))
  const hasDraftExam = computed(() => Boolean(normalizeExamCode(form.examCode)))
  const draftExamName = computed(() => getExamName(form.examCode))
  const currentPayloadSignature = computed(() => JSON.stringify(buildPayload()))
  const previewDirty = computed(
    () => Boolean(preview.value) && Boolean(lastPreviewSignature.value) && lastPreviewSignature.value !== currentPayloadSignature.value
  )
  const gradingRubricWarnings = computed(() => (
    isChoice.value ? [] : collectGradingRubricWarnings(form.gradingRubricDraft, { questionType: form.questionType })
  ))
  const readinessChecklist = computed(() => [
    {
      label: '基本信息',
      ok:
        hasDraftExam.value &&
        Number(form.year) > 0 &&
        Number(form.questionId) > 0 &&
        Boolean(form.section) &&
        Boolean(form.questionType) &&
        Boolean(form.answerType) &&
        Boolean(form.title.trim()),
      detail: hasDraftExam.value
        ? `${form.year || '-'} / ${form.questionId || '-'} / ${form.title.trim() ? '已填写标题' : '待填写标题'}`
        : '请选择考试'
    },
    {
      label: '题型与分值',
      ok: Boolean(form.answerType) && Boolean(form.questionType) && Boolean(form.section) && Number(form.score) > 0,
      detail:
        Number(form.score) > 0
          ? `${questionTypeLabel(form.examCode, form.questionType)} / ${getAnswerTypeLabel(form.answerType)} / ${form.score} 分`
          : '请明确填写分值'
    },
    {
      label: '知识点',
      ok: pointIds.value.length > 0,
      detail: pointIds.value.length ? `${pointIds.value.length} 个知识点` : '至少填写 1 个知识点'
    },
    {
      label: '题干',
      ok: Boolean(form.stem.trim()),
      detail: form.stem.trim() ? `${form.stem.trim().length} 字内容` : '题干不能为空'
    },
    isChoice.value
      ? {
          label: '选项与答案',
          ok: choiceOptions.value.length >= 2 && availableAnswerKeys.value.includes(form.answer),
          detail:
            choiceOptions.value.length >= 2
              ? `${choiceOptions.value.length} 个选项，答案 ${form.answer || '-'}`
              : '至少保留 2 个有效选项'
        }
      : {
          label: '展示小问',
          ok: subQuestions.value.length > 0 || Boolean(form.analysis.trim()),
          detail: subQuestions.value.length ? `${subQuestions.value.length} 个小问` : 'AI 可根据题干自动识别小问'
        },
    ...(isChoice.value
      ? []
      : [
          {
            label: '评分依据流程',
            ok: hasRubricContent(form.gradingRubric, { questionType: form.questionType }),
            detail: hasRubricContent(form.gradingRubric, { questionType: form.questionType })
              ? `正式评分依据已发布（${form.gradingRubric.subQuestions.length} 个评分小项）`
              : hasRubricContent(form.gradingRubricDraft, { questionType: form.questionType })
                ? `已有草稿待审核（${form.gradingRubricDraft.subQuestions.length} 个评分小项）`
                : '尚未生成评分依据草稿'
          }
        ]),
    {
      label: '解析',
      ok: Boolean(form.analysis.trim()),
      detail: form.analysis.trim() ? `${form.analysis.trim().length} 字解析` : '可稍后补充解析'
        }
  ])
  const readinessSummary = computed(() => {
    const checklist = readinessChecklist.value
    const pendingItems = checklist.filter((item) => !item.ok)
    const completedCount = checklist.length - pendingItems.length
    const totalCount = checklist.length

    if (!pendingItems.length) {
      return {
        completedCount,
        totalCount,
        summaryText: '已满足发布前检查',
        isComplete: true
      }
    }

    const visibleLabels = pendingItems.slice(0, 2).map((item) => item.label)
    const remainingCount = pendingItems.length - visibleLabels.length
    const summaryText =
      remainingCount > 0
        ? `待补充：${visibleLabels.join('、')}，等 ${remainingCount} 项待补充`
        : `待补充：${visibleLabels.join('、')}`

    return {
      completedCount,
      totalCount,
      summaryText,
      isComplete: false
    }
  })
  const canPublish = computed(() => hasDraftExam.value && readinessSummary.value.isComplete)
  const publishStatusText = computed(() => (
    !hasDraftExam.value
      ? '请选择考试'
      : readinessSummary.value.isComplete
        ? '已满足发布前检查，可直接发布。'
        : readinessSummary.value.summaryText
  ))
  const publishDisabledReason = computed(() => {
    if (canPublish.value) return ''
    if (!hasDraftExam.value) return '请选择考试'
    return readinessSummary.value.summaryText
  })
  const previewActionLabel = computed(() => {
    const hasPendingPreview = Boolean(preview.value) && previewDirty.value
    if (loadingAction.value === 'preview') {
      return hasPendingPreview ? '刷新中...' : '生成中...'
    }
    return hasPendingPreview ? '刷新预览' : '生成预览'
  })
  const previewActionDisabled = computed(() => loadingAction.value !== '' || !hasDraftExam.value)
  const heroMetrics = computed(() => [
    { label: '考试', value: hasDraftExam.value ? `${form.examCode} · ${draftExamName.value}` : '未选择' },
    { label: '题型', value: isChoice.value ? '选择题' : '主观题' },
    { label: '完成度', value: `${readinessSummary.value.completedCount}/${readinessSummary.value.totalCount}` }
  ])

  function clearFeedback() {
    errorText.value = ''
    successText.value = ''
    copySuccess.value = ''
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

  async function handleAuthFailure(error, fallbackMessage) {
    if (error?.status !== 401 && error?.status !== 403) return false
    await auth.handleAuthExpired(error?.message || fallbackMessage)
    return true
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

  function matchesFilters(question) {
    const keyword = String(filters.value.keyword || '').trim().toLowerCase()
    const normalizedTitle = String(question?.title || '').toLowerCase()
    const normalizedStem = String(question?.stem || '').toLowerCase()
    return (
      (!activeExamCode.value || String(question?.examCode || '') === activeExamCode.value) &&
      (!filters.value.year || Number(question?.year) === Number(filters.value.year)) &&
      (!filters.value.questionId || Number(question?.questionId) === Number(filters.value.questionId)) &&
      (!filters.value.section || String(question?.section || '') === String(filters.value.section)) &&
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

  function markPreviewFresh() {
    lastPreviewSignature.value = currentPayloadSignature.value
  }

  function blockActionWithoutExam() {
    setMessage('error', '请选择考试')
    return false
  }

  function resetForm(nextExamCode = activeExamCode.value) {
    Object.assign(form, createDefaultDraftForm({ includeOverwrite: true, examCode: nextExamCode }))
    form.gradingRubric = createEmptyGradingRubric('published', { questionType: form.questionType })
    form.gradingRubricDraft = createEmptyGradingRubricDraft({ questionType: form.questionType })
    replaceOptions(createDefaultOptions(), 4)
    subQuestionText.value = ''
    pointSearchQuery.value = ''
    preview.value = null
    lastPreviewSignature.value = ''
    gradingRubricDebug.value = null
    gradingRubricReviewWarnings.value = []
    clearFeedback()
  }

  function setDraftExamCode(nextExamCode) {
    if (identityLocked.value) return
    const normalizedExamCode = normalizeExamCode(nextExamCode)
    if (normalizedExamCode === normalizeExamCode(form.examCode)) return

    setExamCode(normalizedExamCode)
    preview.value = null
    lastPreviewSignature.value = ''
    gradingRubricDebug.value = null
    gradingRubricReviewWarnings.value = []
    clearFeedback()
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

  function togglePoint(pointId) {
    const nextSet = new Set(pointIds.value)
    if (nextSet.has(pointId)) nextSet.delete(pointId)
    else nextSet.add(pointId)
    form.pointIdsText = Array.from(nextSet).join(', ')
  }

  const mediaState = useAdminQuestionDraftMedia({
    form,
    uploadImage(file) {
      return uploadQuestionImage(
        {
          examCode: form.examCode,
          year: Number(form.year),
          questionId: Number(form.questionId),
          file
        },
        auth.accessToken.value
      )
    },
    onAuthExpired(message) {
      auth.handleAuthExpired(message)
    },
    clearFeedback,
    setMessage
  })

  async function loadAuthoringMetadata(section = '') {
    if (!hasDraftExam.value) {
      questionTypeMetadata.value = []
      return
    }

    loadingMetadata.value = true
    try {
      const response = await getAuthoringMetadata(
        {
          examCode: form.examCode,
          section: String(section || '').trim()
        },
        auth.accessToken.value
      )
      questionTypeMetadata.value = Array.isArray(response?.items) ? response.items : []
    } catch (error) {
      questionTypeMetadata.value = []
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '题型元数据读取失败，请稍后重试')
    } finally {
      loadingMetadata.value = false
    }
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
          ...filters.value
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
      applyQuestionToForm(response.question)
      preview.value = response
      markPreviewFresh()
      gradingRubricDebug.value = null
      gradingRubricReviewWarnings.value = []
      pointSearchQuery.value = ''
      setMessage('success', response.message || '题目已载入，可继续编辑。')
      syncResultItem(response)
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '读取题目失败，请稍后重试')
    } finally {
      loadingExisting.value = false
    }
  }

  async function runAction(action) {
    if (!hasDraftExam.value) {
      blockActionWithoutExam()
      return
    }

    clearFeedback()
    loadingAction.value = action

    try {
      const payload = buildPayload()
      const response =
        action === 'preview'
          ? await previewQuestionDraft(payload, auth.accessToken.value)
          : action === 'save'
            ? await saveQuestionMarkdown(payload, auth.accessToken.value)
            : await publishQuestionDraft(payload, auth.accessToken.value)

      preview.value = response
      if (response?.question) {
        applyQuestionToForm(response.question)
      }
      markPreviewFresh()
      form.gradingRubric = normalizeGradingRubric(response?.question?.gradingRubric, 'published', { questionType: form.questionType })
      form.gradingRubricDraft = normalizeGradingRubricDraft(response?.question?.gradingRubricDraft, { questionType: form.questionType })
      syncResultItem(response)

      if (action === 'publish') {
        emitQuestionBankUpdate({
          affectedYears: [Number(response?.question?.year || payload.year)],
          questionUid: response?.question?.questionUid || '',
          reason: 'admin-authoring-publish'
        })
      }

      const successMessage =
        action === 'save'
          ? '源文件已保存到题库目录。'
          : action === 'publish'
            ? '题目已保存并发布到题库。'
            : response.message || '预览已生成。'

      setMessage('success', successMessage)
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '录题操作失败，请稍后重试')
    } finally {
      loadingAction.value = ''
    }
  }

  async function copyMarkdown() {
    if (!markdownOutput.value) return
    try {
      await navigator.clipboard.writeText(markdownOutput.value)
      copySuccess.value = '导出内容已复制到剪贴板'
    } catch {
      copySuccess.value = '当前环境不支持自动复制'
    }
  }

  async function generateGradingRubric() {
    clearFeedback()
    if (!hasDraftExam.value) {
      blockActionWithoutExam()
      return
    }
    if (isChoice.value) {
      setMessage('error', '只有主观题支持生成评分依据。')
      return
    }
    generatingRubric.value = true
    try {
      const response = await generateGradingRubricDraft(buildPayload(), auth.accessToken.value)
      setSubQuestionsFromItems(response?.subQuestions)
      form.gradingRubricDraft = normalizeGradingRubricDraft(response?.gradingRubricDraft, { questionType: form.questionType })
      gradingRubricDebug.value = response?.debug || null
      gradingRubricReviewWarnings.value = Array.isArray(response?.reviewWarnings) ? response.reviewWarnings : []
      setMessage('success', response?.message || '已自动识别整题小问并生成评分依据草稿')
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '评分依据生成失败，请稍后重试')
    } finally {
      generatingRubric.value = false
    }
  }

  function publishGradingRubricDraft() {
    form.gradingRubric = buildPublishedRubricFromDraft(form.gradingRubricDraft, 'admin', { questionType: form.questionType })
    setMessage('success', '评分依据草稿已转为当前正式版，请继续保存或发布题目。')
  }

  watch(
    () => activeExamCode.value,
    (examCode, previousExamCode) => {
      if (examCode === previousExamCode) return
      filters.value.section = ''
      items.value = []
      if (identityLocked.value || normalizeExamCode(form.examCode) !== normalizeExamCode(examCode)) {
        resetForm(examCode)
      }
    },
    { immediate: true }
  )

  watch(
    () => [form.examCode, form.section],
    ([examCode, section], [previousExamCode, previousSection] = []) => {
      if (examCode === previousExamCode && section === previousSection) return
      if (!examCode) {
        questionTypeMetadata.value = []
        return
      }
      loadAuthoringMetadata(section)
    },
    { immediate: true }
  )

  adminAuthoringStore = {
    MAX_CHOICE_OPTIONS,
    examOptions: ADMIN_EXAM_OPTIONS,
    activeExamCode,
    activeExamName,
    hasSelectedExam,
    hasDraftExam,
    draftExamName,
    form,
    filters: filters.value,
    items,
    options,
    subQuestionText,
    loadingMetadata,
    loadingList,
    loadingExisting,
    loadingAction,
    errorText,
    successText,
    copySuccess,
    generatingRubric,
    gradingRubricDebug,
    gradingRubricReviewWarnings,
    gradingRubricWarnings,
    previewQuestion,
    previewDirty,
    readinessSummary,
    canPublish,
    publishStatusText,
    publishDisabledReason,
    previewActionLabel,
    previewActionDisabled,
    heroMetrics,
    markdownOutput,
    pointIds,
    pointSuggestions,
    selectedPointEntries,
    pointSearchQuery,
    filteredPointSuggestions,
    availableAnswerKeys,
    isChoice,
    searchSectionOptions,
    sectionOptions,
    questionTypeOptions,
    answerTypeOptions,
    identityLocked,
    selectedQuestionUid,
    questionTypeLabel,
    sectionLabel,
    answerTypeLabel: getAnswerTypeLabel,
    syncStatusTone,
    formatSyncStatus,
    ensureAnswerStillValid,
    loadQuestionResults,
    loadExistingByUid,
    runAction,
    generateGradingRubric,
    publishGradingRubricDraft,
    copyMarkdown,
    resetForm,
    setDraftExamCode,
    addOption,
    removeOption,
    togglePoint,
    ...mediaState
  }

  return adminAuthoringStore
}
