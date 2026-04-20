import { computed, reactive, ref, watch } from 'vue'
import {
  ADMIN_EXAM_OPTIONS,
  getExamName,
  normalizeExamCode
} from '../../admin/utils/examConfig'
import {
  buildGuideTargetLabel,
  createDefaultGuideForm,
  formatGuideSyncStatus,
  getGuideChapterOptions,
  getGuidePointOptions,
  getGuideSectionOptions,
  syncGuideStatusTone
} from '../../admin/utils/guideAuthoring'
import { router } from '../../router'
import {
  loadExistingGuideDraft,
  previewGuideDraft,
  publishGuideDraft,
  saveGuideMarkdown,
  uploadGuideImage
} from '../../repositories/adminGuidesRepository'
import { useAdminAuthStore } from './useAdminAuthStore'

let adminGuidesStore = null

export function useAdminGuidesStore() {
  if (adminGuidesStore) return adminGuidesStore

  const auth = useAdminAuthStore()
  const activeExamCode = computed(() => normalizeExamCode(router.currentRoute.value.query?.exam))
  const hasSelectedExam = computed(() => Boolean(activeExamCode.value))
  const activeExamName = computed(() => getExamName(activeExamCode.value))
  const form = reactive(createDefaultGuideForm(activeExamCode.value))
  const loadingAction = ref('')
  const loadingExisting = ref(false)
  const uploadingImage = ref(false)
  const errorText = ref('')
  const successText = ref('')
  const copySuccess = ref('')
  const preview = ref(null)
  const lastPreviewSignature = ref('')
  const contentSelection = reactive({ start: 0, end: 0 })

  const sectionOptions = computed(() => getGuideSectionOptions(form.examCode))
  const chapterOptions = computed(() => getGuideChapterOptions(form.examCode, form.section))
  const pointOptions = computed(() => getGuidePointOptions(form.examCode, form.section, form.chapterNumber))
  const previewGuide = computed(() => preview.value?.guide || null)
  const markdownOutput = computed(() => preview.value?.markdown || '')
  const targetPath = computed(() => preview.value?.targetPath || '')
  const savedPath = computed(() => preview.value?.savedPath || '')
  const sourceSummary = computed(() => preview.value?.sourceSummary || null)
  const previewModeLabel = computed(() => (preview.value ? '完整预览' : '未生成'))
  const currentPayloadSignature = computed(() => JSON.stringify(buildPayload()))
  const previewDirty = computed(
    () => Boolean(preview.value) && Boolean(lastPreviewSignature.value) && lastPreviewSignature.value !== currentPayloadSignature.value
  )
  const heroMetrics = computed(() => [
    { label: '考试', value: hasSelectedExam.value ? `${activeExamCode.value} · ${activeExamName.value}` : '未选择' },
    { label: '目标层级', value: form.kind === 'subject' ? '分册总览' : form.kind === 'chapter' ? '章节导读' : '考点讲解' },
    { label: '当前目标', value: buildGuideTargetLabel(form) }
  ])
  const operationFacts = computed(() => [
    { label: '预览方式', value: previewModeLabel.value, tone: 'info' },
    { label: '保存位置', value: targetPath.value || '未生成', tone: targetPath.value ? 'success' : 'neutral' },
    {
      label: '发布状态',
      value: sourceSummary.value ? formatGuideSyncStatus(sourceSummary.value.syncStatus) : preview.value?.publishAction || '未发布',
      tone: sourceSummary.value ? syncGuideStatusTone(sourceSummary.value.syncStatus) : preview.value?.publishAction ? 'success' : 'neutral'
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

  function markPreviewFresh() {
    lastPreviewSignature.value = currentPayloadSignature.value
  }

  function rememberContentSelection(event) {
    const target = event?.target
    if (!target) return
    contentSelection.start = Number.isInteger(target.selectionStart) ? target.selectionStart : String(form.contentMarkdown || '').length
    contentSelection.end = Number.isInteger(target.selectionEnd) ? target.selectionEnd : String(form.contentMarkdown || '').length
  }

  function insertMarkdownAtSelection(markdownSnippet) {
    const source = String(form.contentMarkdown || '')
    const start = Math.max(0, Number(contentSelection.start) || 0)
    const end = Math.max(start, Number(contentSelection.end) || start)
    const prefix = source.slice(0, start)
    const suffix = source.slice(end)
    const separatorBefore = prefix && !prefix.endsWith('\n') ? '\n' : ''
    const separatorAfter = suffix && !suffix.startsWith('\n') ? '\n' : ''
    form.contentMarkdown = `${prefix}${separatorBefore}${markdownSnippet}${separatorAfter}${suffix}`.trim()
  }

  function buildPayload() {
    return {
      examCode: form.examCode,
      kind: form.kind,
      section: form.section,
      chapterNumber: form.kind === 'chapter' || form.kind === 'point' ? form.chapterNumber : '',
      pointId: form.kind === 'point' ? form.pointId : '',
      title: form.title.trim(),
      summary: form.summary.trim(),
      contentMarkdown: form.contentMarkdown.trim(),
      overwrite: Boolean(form.overwrite)
    }
  }

  function blockActionWithoutExam() {
    setMessage('error', '请选择考试')
    return false
  }

  function syncDependentFields() {
    const normalizedExamCode = normalizeExamCode(form.examCode)
    if (form.examCode !== normalizedExamCode) {
      form.examCode = normalizedExamCode
    }

    if (!normalizedExamCode) {
      form.section = ''
      form.chapterNumber = ''
      form.pointId = ''
      return
    }

    if (!sectionOptions.value.some((item) => item.value === form.section)) {
      form.section = sectionOptions.value[0]?.value || ''
    }

    if (!chapterOptions.value.length) {
      form.chapterNumber = ''
      form.pointId = ''
      return
    }

    if (form.kind !== 'subject' && !chapterOptions.value.some((item) => item.chapterNumber === form.chapterNumber)) {
      form.chapterNumber = chapterOptions.value[0]?.chapterNumber || ''
    }

    if (form.kind === 'point') {
      if (!pointOptions.value.some((item) => item.id === form.pointId)) {
        form.pointId = pointOptions.value[0]?.id || ''
      }
      return
    }

    form.pointId = ''
  }

  async function runAction(action) {
    if (!hasSelectedExam.value) {
      blockActionWithoutExam()
      return
    }

    clearFeedback()
    loadingAction.value = action

    try {
      const payload = buildPayload()
      const response =
        action === 'preview'
          ? await previewGuideDraft(payload, auth.accessToken.value)
          : action === 'save'
            ? await saveGuideMarkdown(payload, auth.accessToken.value)
            : await publishGuideDraft(payload, auth.accessToken.value)

      preview.value = response
      markPreviewFresh()
      setMessage('success', response.message || '操作成功')
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '讲解工作台操作失败，请稍后重试')
    } finally {
      loadingAction.value = ''
    }
  }

  async function loadExisting() {
    if (!hasSelectedExam.value) {
      blockActionWithoutExam()
      return
    }

    clearFeedback()
    loadingExisting.value = true

    try {
      const response = await loadExistingGuideDraft(buildPayload(), auth.accessToken.value)
      preview.value = response
      markPreviewFresh()
      Object.assign(form, {
        examCode: response.guide.examCode,
        kind: response.guide.kind,
        section: response.guide.section,
        chapterNumber: response.guide.chapterNumber || '',
        pointId: response.guide.pointId || '',
        title: response.guide.title,
        summary: response.guide.summary,
        contentMarkdown: response.guide.contentMarkdown,
        overwrite: form.overwrite
      })
      syncDependentFields()
      setMessage('success', response.message || '讲解已载入')
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '读取讲解失败，请稍后重试')
    } finally {
      loadingExisting.value = false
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

  async function uploadContentImage(file) {
    if (!file) return
    if (!hasSelectedExam.value) {
      blockActionWithoutExam()
      return
    }

    clearFeedback()
    uploadingImage.value = true

    try {
      const target = form.kind === 'subject' ? 'subject' : form.kind === 'chapter' ? `chapter-${form.chapterNumber}` : form.pointId
      const response = await uploadGuideImage(
        {
          examCode: form.examCode,
          section: form.section,
          kind: form.kind,
          target,
          file
        },
        auth.accessToken.value
      )
      insertMarkdownAtSelection(response.markdown)
      setMessage('success', response.message || '配图已上传')
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '图片上传失败，请稍后重试')
    } finally {
      uploadingImage.value = false
    }
  }

  function resetForm() {
    Object.assign(form, createDefaultGuideForm(activeExamCode.value))
    preview.value = null
    lastPreviewSignature.value = ''
    clearFeedback()
    syncDependentFields()
  }

  watch(
    () => activeExamCode.value,
    (examCode, previousExamCode) => {
      if (examCode === previousExamCode) return
      resetForm()
    },
    { immediate: true }
  )

  watch(
    () => [form.examCode, form.section, form.kind, form.chapterNumber],
    () => {
      syncDependentFields()
    },
    { immediate: true }
  )

  adminGuidesStore = {
    examOptions: ADMIN_EXAM_OPTIONS,
    activeExamCode,
    activeExamName,
    hasSelectedExam,
    form,
    loadingAction,
    loadingExisting,
    uploadingImage,
    errorText,
    successText,
    copySuccess,
    previewGuide,
    previewDirty,
    heroMetrics,
    operationFacts,
    markdownOutput,
    targetPath,
    savedPath,
    sourceSummary,
    sectionOptions,
    chapterOptions,
    pointOptions,
    loadExisting,
    runAction,
    copyMarkdown,
    rememberContentSelection,
    uploadContentImage,
    resetForm
  }

  return adminGuidesStore
}
