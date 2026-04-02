import { computed, ref } from 'vue'
import { emitQuestionBankUpdate } from '../../utils/questionBankSync'
import {
  MAX_CHOICE_OPTIONS,
  createDefaultDraftForm,
  createDefaultOptions,
  getDefaultYear,
  optionAlphabet,
  useAdminQuestionDraftForm
} from '../../admin/composables/useAdminQuestionDraftForm'
import { useAdminQuestionDraftMedia } from '../../admin/composables/useAdminQuestionDraftMedia'
import {
  loadExistingQuestionDraft,
  generateGradingRubricDraft,
  previewQuestionDraft,
  publishQuestionDraft,
  saveQuestionMarkdown,
  uploadQuestionImage
} from '../../repositories/adminAuthoringRepository'
import { useAdminAuthStore } from './useAdminAuthStore'
import {
  buildPublishedRubricFromDraft,
  collectGradingRubricWarnings,
  createEmptyGradingRubric,
  createEmptyGradingRubricDraft,
  normalizeGradingRubric,
  normalizeGradingRubricDraft
} from '../../admin/utils/gradingRubric'

let adminAuthoringStore = null

export function useAdminAuthoringStore() {
  if (adminAuthoringStore) return adminAuthoringStore

  const auth = useAdminAuthStore()
  const {
    form,
    options,
    subQuestionText,
    pointIds,
    pointSuggestions,
    subQuestions,
    choiceOptions,
    availableAnswerKeys,
    isChoice,
    ensureAnswerStillValid,
    replaceOptions,
    buildPayload,
    applyQuestionToForm,
    setSubQuestionsFromItems,
    questionTypeLabel,
    subjectLabel
  } = useAdminQuestionDraftForm({ includeOverwrite: true })

  const loadForm = ref({
    year: form.year,
    questionId: form.questionId
  })
  const loadingAction = ref('')
  const loadingExisting = ref(false)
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
  const targetPath = computed(() => preview.value?.targetPath || '')
  const savedPath = computed(() => preview.value?.savedPath || '')
  const sourceSummary = computed(() => preview.value?.sourceSummary || null)
  const currentPayloadSignature = computed(() => JSON.stringify(buildPayload()))
  const previewDirty = computed(
    () => Boolean(preview.value) && Boolean(lastPreviewSignature.value) && lastPreviewSignature.value !== currentPayloadSignature.value
  )
  const gradingRubricWarnings = computed(() => (isChoice.value ? [] : collectGradingRubricWarnings(form.gradingRubricDraft)))
  const previewModeLabel = computed(() => (preview.value ? '完整预览' : '未生成'))
  const readinessChecklist = computed(() => [
    {
      label: '基本信息',
      ok: Number(form.year) > 0 && Number(form.questionId) > 0 && Boolean(form.title.trim()),
      detail: `${form.year || '-'} / ${form.questionId || '-'} / ${form.title.trim() ? '已填写标题' : '待填写标题'}`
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
            ok: Boolean(form.gradingRubric?.subQuestions?.length),
            detail: form.gradingRubric?.subQuestions?.length
              ? `正式评分依据已发布（${form.gradingRubric.subQuestions.length} 个评分小项）`
              : form.gradingRubricDraft?.subQuestions?.length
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
  const heroMetrics = computed(() => [
    { label: '流程', value: '录入 -> 预览 -> 保存 -> 发布' },
    { label: '题型', value: isChoice.value ? '选择题' : '主观题' },
    { label: '完成度', value: `${readinessChecklist.value.filter((item) => item.ok).length}/${readinessChecklist.value.length}` }
  ])
  const operationFacts = computed(() => [
    { label: '预览方式', value: previewModeLabel.value, tone: 'info' },
    { label: '保存位置', value: targetPath.value || '未生成', tone: targetPath.value ? 'success' : 'neutral' },
    {
      label: '发布状态',
      value: sourceSummary.value ? formatSyncStatus(sourceSummary.value.syncStatus) : preview.value?.publishAction || '未发布',
      tone: sourceSummary.value ? syncStatusTone(sourceSummary.value.syncStatus) : preview.value?.publishAction ? 'success' : 'neutral'
    }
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

  function formatLoadedFrom(loadedFrom) {
    if (loadedFrom === 'markdown') return '源文件'
    if (loadedFrom === 'database') return '已发布内容'
    return '当前内容'
  }

  function syncLoaderWithCurrentForm() {
    loadForm.value.year = Number(form.year) || getDefaultYear()
    loadForm.value.questionId = Number(form.questionId) || 1
  }

  function markPreviewFresh() {
    lastPreviewSignature.value = currentPayloadSignature.value
  }

  function resetForm() {
    Object.assign(form, createDefaultDraftForm({ includeOverwrite: true }))
    form.gradingRubric = createEmptyGradingRubric()
    form.gradingRubricDraft = createEmptyGradingRubricDraft()
    replaceOptions(createDefaultOptions(), 4)
    subQuestionText.value = ''
    preview.value = null
    lastPreviewSignature.value = ''
    gradingRubricDebug.value = null
    gradingRubricReviewWarnings.value = []
    syncLoaderWithCurrentForm()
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

  async function loadExisting() {
    clearFeedback()
    loadingExisting.value = true

    try {
      const response = await loadExistingQuestionDraft(
        { year: Number(loadForm.value.year), questionId: Number(loadForm.value.questionId) },
        auth.accessToken.value
      )
      applyQuestionToForm(response.question)
      preview.value = response
      markPreviewFresh()
      gradingRubricDebug.value = null
      gradingRubricReviewWarnings.value = []
      syncLoaderWithCurrentForm()
      setMessage('success', response.message || '题目已载入，可继续编辑。')
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '读取题目失败，请稍后重试')
    } finally {
      loadingExisting.value = false
    }
  }

  async function runAction(action) {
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
      markPreviewFresh()
      form.gradingRubric = normalizeGradingRubric(response?.question?.gradingRubric)
      form.gradingRubricDraft = normalizeGradingRubricDraft(response?.question?.gradingRubricDraft)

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
    if (form.type !== 'subjective') {
      setMessage('error', '只有主观题支持生成评分依据。')
      return
    }
    generatingRubric.value = true
    try {
      const response = await generateGradingRubricDraft(buildPayload(), auth.accessToken.value)
      setSubQuestionsFromItems(response?.subQuestions)
      form.gradingRubricDraft = normalizeGradingRubricDraft(response?.gradingRubricDraft)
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
    form.gradingRubric = buildPublishedRubricFromDraft(form.gradingRubricDraft, 'admin')
    setMessage('success', '评分依据草稿已转为当前正式版，请继续保存或发布题目。')
  }

  syncLoaderWithCurrentForm()

  adminAuthoringStore = {
    MAX_CHOICE_OPTIONS,
    form,
    loadForm: loadForm.value,
    options,
    subQuestionText,
    loadingAction,
    loadingExisting,
    errorText,
    successText,
    copySuccess,
    generatingRubric,
    gradingRubricDebug,
    gradingRubricReviewWarnings,
    gradingRubricWarnings,
    previewQuestion,
    previewDirty,
    readinessChecklist,
    heroMetrics,
    operationFacts,
    markdownOutput,
    targetPath,
    savedPath,
    sourceSummary,
    pointIds,
    pointSuggestions,
    availableAnswerKeys,
    isChoice,
    questionTypeLabel,
    subjectLabel,
    syncStatusTone,
    formatSyncStatus,
    formatLoadedFrom,
    ensureAnswerStillValid,
    syncLoaderWithCurrentForm,
    loadExisting,
    runAction,
    generateGradingRubric,
    publishGradingRubricDraft,
    copyMarkdown,
    resetForm,
    addOption,
    removeOption,
    togglePoint,
    ...mediaState
  }

  return adminAuthoringStore
}
