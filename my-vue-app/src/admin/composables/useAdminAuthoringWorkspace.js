import { computed, onMounted, reactive, ref } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import { emitQuestionBankUpdate } from '../../utils/questionBankSync'
import {
  MAX_CHOICE_OPTIONS,
  createDefaultDraftForm,
  createDefaultOptions,
  getDefaultYear,
  optionAlphabet,
  useAdminQuestionDraftForm
} from './useAdminQuestionDraftForm'
import { useAdminQuestionDraftMedia } from './useAdminQuestionDraftMedia'
import {
  loadExistingQuestionDraft,
  previewQuestionDraft,
  publishQuestionDraft,
  saveQuestionMarkdown
} from '../../repositories/adminAuthoringRepository'

export function useAdminAuthoringWorkspace(props, emit) {
  // 录题工作区负责“草稿编辑 -> 预览 -> 保存 Markdown -> 发布题库”整条链路。
  // 表单、图片上传、预览状态和发布后的题库同步通知都在这里统一编排。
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
    questionTypeLabel,
    subjectLabel
  } = useAdminQuestionDraftForm({ includeOverwrite: true })

  const loadForm = reactive({ year: form.year, questionId: form.questionId })
  const loadingAction = ref('')
  const loadingExisting = ref(false)
  const errorText = ref('')
  const successText = ref('')
  const copySuccess = ref('')
  const preview = ref(null)
  const lastPreviewSignature = ref('')

  const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()

  const {
    uploadingImage,
    stemTextareaRef,
    analysisTextareaRef,
    stemImageInputRef,
    setStemTextareaRef,
    setAnalysisTextareaRef,
    setStemImageInputRef,
    rememberStemSelection,
    rememberAnalysisSelection,
    openStemImagePicker,
    handleStemImageSelected,
    handleStemPaste,
    handleAnalysisPaste,
    handleOptionPaste
  } = useAdminQuestionDraftMedia({
    form,
    getAccessToken: () => props.accessToken,
    onAuthExpired() {
      emit('auth-expired')
    },
    clearFeedback,
    setMessage
  })

  const previewQuestion = computed(() => preview.value?.question || null)
  const markdownOutput = computed(() => preview.value?.markdown || '')
  const targetPath = computed(() => preview.value?.targetPath || '')
  const savedPath = computed(() => preview.value?.savedPath || '')
  const sourceSummary = computed(() => preview.value?.sourceSummary || null)
  const currentPayloadSignature = computed(() => JSON.stringify(buildPayload()))
  const previewDirty = computed(
    () => Boolean(preview.value) && Boolean(lastPreviewSignature.value) && lastPreviewSignature.value !== currentPayloadSignature.value
  )
  const previewModeLabel = computed(() => (preview.value ? '完整预览' : '未生成'))
  const readinessChecklist = computed(() => [
    // 就绪清单主要用于提示当前草稿距离“可发布”还有哪些缺口，
    // 它是运营反馈，不替代底层的真正校验。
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
          label: '主观题结构',
          ok: subQuestions.value.length > 0 || Boolean(form.analysis.trim()),
          detail: subQuestions.value.length ? `${subQuestions.value.length} 个小问` : '可补充小问或解析'
        },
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

  function handleAuthFailure(error, fallbackMessage) {
    if (error?.status !== 401 && error?.status !== 403) return false
    emit('auth-expired')
    setMessage('error', error?.message || fallbackMessage)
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
    loadForm.year = Number(form.year) || getDefaultYear()
    loadForm.questionId = Number(form.questionId) || 1
  }

  function markPreviewFresh() {
    lastPreviewSignature.value = currentPayloadSignature.value
  }

  function resetForm() {
    // 重置时不仅清表单，也要清掉预览与签名，避免右栏还残留上一题的生成结果。
    Object.assign(form, createDefaultDraftForm({ includeOverwrite: true }))
    replaceOptions(createDefaultOptions(), 4)
    subQuestionText.value = ''
    preview.value = null
    lastPreviewSignature.value = ''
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

  async function loadExisting() {
    clearFeedback()
    loadingExisting.value = true

    try {
      // 读取已有题目后，左侧表单和右侧预览一起切到同一份服务端快照。
      const response = await loadExistingQuestionDraft(
        { year: Number(loadForm.year), questionId: Number(loadForm.questionId) },
        props.accessToken
      )
      applyQuestionToForm(response.question)
      preview.value = response
      markPreviewFresh()
      syncLoaderWithCurrentForm()
      setMessage('success', response.message || '题目已载入，可继续编辑。')
    } catch (error) {
      if (handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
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
      // preview/save/publish 共用同一份 payload，只是后端执行的动作不同。
      const response =
        action === 'preview'
          ? await previewQuestionDraft(payload, props.accessToken)
          : action === 'save'
            ? await saveQuestionMarkdown(payload, props.accessToken)
            : await publishQuestionDraft(payload, props.accessToken)

      preview.value = response
      markPreviewFresh()

      if (action === 'publish') {
        // 发布成功后广播题库更新，让学习端和管理端其他页面可以局部刷新受影响年份。
        emitQuestionBankUpdate({
          affectedYears: [Number(response?.question?.year || payload.year)],
          questionUid: response?.question?.questionUid || '',
          reason: 'admin-authoring-publish'
        })
      }

      const successMessage =
        action === 'save'
          ? response.message || '源文件已保存到题库目录。'
          : action === 'publish'
            ? response.message || '题目已保存并发布到题库。'
            : response.message || '预览已生成。'

      setMessage('success', successMessage)
    } catch (error) {
      if (handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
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

  onMounted(async () => {
    await ensureMarkdownRuntime()
    ensureAnswerStillValid()
  })

  return {
    MAX_CHOICE_OPTIONS,
    form,
    loadForm,
    options,
    subQuestionText,
    loadingAction,
    loadingExisting,
    errorText,
    successText,
    copySuccess,
    preview,
    previewQuestion,
    lastPreviewSignature,
    previewDirty,
    previewModeLabel,
    readinessChecklist,
    heroMetrics,
    operationFacts,
    markdownOutput,
    targetPath,
    savedPath,
    sourceSummary,
    renderMarkdown,
    pointIds,
    pointSuggestions,
    subQuestions,
    choiceOptions,
    availableAnswerKeys,
    isChoice,
    uploadingImage,
    stemTextareaRef,
    analysisTextareaRef,
    stemImageInputRef,
    setStemTextareaRef,
    setAnalysisTextareaRef,
    setStemImageInputRef,
    rememberStemSelection,
    rememberAnalysisSelection,
    openStemImagePicker,
    handleStemImageSelected,
    handleStemPaste,
    handleAnalysisPaste,
    handleOptionPaste,
    questionTypeLabel,
    subjectLabel,
    syncStatusTone,
    formatSyncStatus,
    formatLoadedFrom,
    ensureAnswerStillValid,
    syncLoaderWithCurrentForm,
    loadExisting,
    runAction,
    copyMarkdown,
    resetForm,
    addOption,
    removeOption,
    togglePoint
  }
}
