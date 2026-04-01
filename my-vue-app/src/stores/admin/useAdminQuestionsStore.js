import { computed, ref } from 'vue'
import { emitQuestionBankUpdate } from '../../utils/questionBankSync'
import {
  MAX_CHOICE_OPTIONS,
  optionAlphabet,
  useAdminQuestionDraftForm
} from '../../admin/composables/useAdminQuestionDraftForm'
import { useAdminQuestionDraftMedia } from '../../admin/composables/useAdminQuestionDraftMedia'
import { generateGradingRubricDraft, previewQuestionDraft, uploadQuestionImage } from '../../repositories/adminAuthoringRepository'
import {
  getAdminQuestionDetail,
  listAdminQuestions,
  updateAdminQuestion
} from '../../repositories/adminQuestionsRepository'
import { useAdminAuthStore } from './useAdminAuthStore'
import {
  buildPublishedRubricFromDraft,
  collectGradingRubricWarnings,
  normalizeGradingRubric,
  normalizeGradingRubricDraft
} from '../../admin/utils/gradingRubric'

let adminQuestionsStore = null

export function useAdminQuestionsStore() {
  if (adminQuestionsStore) return adminQuestionsStore

  const auth = useAdminAuthStore()
  const filters = ref({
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
    setSubQuestionsFromItems,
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
  const generatingRubric = ref(false)
  const gradingRubricDebug = ref(null)
  const gradingRubricReviewWarnings = ref([])
  const loadingList = ref(false)
  const loadingDetail = ref(false)
  const saving = ref(false)
  const previewing = ref(false)
  const items = ref([])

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
  const gradingRubricWarnings = computed(() => (isChoice.value ? [] : collectGradingRubricWarnings(form.gradingRubricDraft)))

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

  async function handleAuthFailure(error, fallbackMessage) {
    if (error?.status !== 401 && error?.status !== 403) return false
    await auth.handleAuthExpired(error?.message || fallbackMessage)
    return true
  }

  function applyQuestion(question) {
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
      const response = await listAdminQuestions(filters.value, auth.accessToken.value)
      items.value = Array.isArray(response?.items) ? response.items : []

      if (autoSelect && items.value.length > 0) {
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
        gradingRubricDebug.value = null
        gradingRubricReviewWarnings.value = []
      }
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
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
      const response = await getAdminQuestionDetail(questionUid, auth.accessToken.value)
      selectedQuestionUid.value = questionUid
      selectedSummary.value = response.question
      sourceSummary.value = response.sourceSummary || null
      relationSummary.value = response.relationSummary || null
      migrationSummary.value = null
      markdownOutput.value = response.markdown || ''
      targetPath.value = response.targetPath || ''
      preview.value = response
      applyQuestion(response.question)
      gradingRubricDebug.value = null
      gradingRubricReviewWarnings.value = []
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '题目详情加载失败，请稍后重试')
    } finally {
      loadingDetail.value = false
    }
  }

  async function runPreview() {
    previewing.value = true
    clearFeedback()

    try {
      const response = await previewQuestionDraft(buildPayload(), auth.accessToken.value)
      preview.value = response
      markdownOutput.value = response.markdown || ''
      targetPath.value = response.targetPath || ''
      form.gradingRubric = normalizeGradingRubric(response?.question?.gradingRubric)
      form.gradingRubricDraft = normalizeGradingRubricDraft(response?.question?.gradingRubricDraft)
      setMessage('success', response.message || '预览已更新')
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '题目预览失败，请检查字段')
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
      const response = await updateAdminQuestion(selectedQuestionUid.value, buildPayload(), auth.accessToken.value)
      selectedSummary.value = response.question
      sourceSummary.value = response.sourceSummary || null
      relationSummary.value = response.relationSummary || null
      migrationSummary.value = response.migrationSummary || null
      markdownOutput.value = response.markdown || ''
      targetPath.value = response.targetPath || ''
      preview.value = response
      form.gradingRubric = normalizeGradingRubric(response?.question?.gradingRubric)
      form.gradingRubricDraft = normalizeGradingRubricDraft(response?.question?.gradingRubricDraft)

      emitQuestionBankUpdate({
        affectedYears: [previousYear, Number(response?.question?.year)],
        questionUid: response?.question?.questionUid || selectedQuestionUid.value,
        reason: 'admin-question-update'
      })

      applyQuestion(response.question)
      setMessage('success', response.message || '题目已保存')
      await loadList({ autoSelect: false, preserveFeedback: true })
    } catch (error) {
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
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
    setMessage('success', '评分依据草稿已转为当前正式版，请点击“保存更改”写入题库。')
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

  adminQuestionsStore = {
    MAX_CHOICE_OPTIONS,
    filters: filters.value,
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
    generatingRubric,
    gradingRubricDebug,
    gradingRubricReviewWarnings,
    gradingRubricWarnings,
    loadingList,
    loadingDetail,
    saving,
    previewing,
    items,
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
    generateGradingRubric,
    publishGradingRubricDraft,
    togglePoint,
    addOption,
    removeOption,
    ...mediaState
  }

  return adminQuestionsStore
}
