import { computed, reactive, ref, watch } from 'vue'
import {
  SUBJECT_OPTIONS,
  buildGuideTargetLabel,
  createDefaultGuideForm,
  formatGuideSyncStatus,
  getGuideChapterOptions,
  getGuidePointOptions,
  syncGuideStatusTone
} from '../../admin/utils/guideAuthoring'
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
  const form = reactive(createDefaultGuideForm())
  const loadingAction = ref('')
  const loadingExisting = ref(false)
  const uploadingImage = ref(false)
  const errorText = ref('')
  const successText = ref('')
  const copySuccess = ref('')
  const preview = ref(null)
  const lastPreviewSignature = ref('')
  const contentSelection = reactive({ start: 0, end: 0 })

  const chapterOptions = computed(() => getGuideChapterOptions(form.subject))
  const pointOptions = computed(() => getGuidePointOptions(form.subject, form.chapterNumber))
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
    { label: '链路', value: '录入 -> 预览 -> 保存 -> 发布' },
    { label: '目标层级', value: form.kind === 'subject' ? '学科' : form.kind === 'chapter' ? '章节' : '考点' },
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
      kind: form.kind,
      subject: form.subject,
      chapterNumber: form.kind === 'chapter' ? form.chapterNumber : '',
      pointId: form.kind === 'point' ? form.pointId : '',
      title: form.title.trim(),
      summary: form.summary.trim(),
      contentMarkdown: form.contentMarkdown.trim(),
      overwrite: Boolean(form.overwrite)
    }
  }

  function syncDependentFields() {
    if (!chapterOptions.value.length) {
      form.chapterNumber = ''
      form.pointId = ''
      return
    }

    if (!chapterOptions.value.some((item) => item.chapterNumber === form.chapterNumber)) {
      form.chapterNumber = chapterOptions.value[0]?.chapterNumber || ''
    }

    if (form.kind === 'point' && !pointOptions.value.some((item) => item.id === form.pointId)) {
      form.pointId = pointOptions.value[0]?.id || ''
    }
  }

  async function runAction(action) {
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
    clearFeedback()
    loadingExisting.value = true

    try {
      const response = await loadExistingGuideDraft(buildPayload(), auth.accessToken.value)
      preview.value = response
      markPreviewFresh()
      Object.assign(form, {
        kind: response.guide.kind,
        subject: response.guide.subject,
        chapterNumber: response.guide.chapterNumber || form.chapterNumber,
        pointId: response.guide.pointId || form.pointId,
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

    clearFeedback()
    uploadingImage.value = true

    try {
      const target = form.kind === 'subject' ? 'subject' : form.kind === 'chapter' ? `chapter-${form.chapterNumber}` : form.pointId
      const response = await uploadGuideImage(
        {
          subject: form.subject,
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
    Object.assign(form, createDefaultGuideForm())
    preview.value = null
    lastPreviewSignature.value = ''
    clearFeedback()
    syncDependentFields()
  }

  watch(
    () => [form.subject, form.kind, form.chapterNumber],
    () => {
      syncDependentFields()
    },
    { immediate: true }
  )

  adminGuidesStore = {
    SUBJECT_OPTIONS,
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
