import { computed, reactive, ref } from 'vue'
import { generateGradingRubricDraft } from '../../../repositories/adminAuthoringRepository'
import {
  ESSAY_RUBRIC_TEMPLATE_KEY,
  buildPublishedRubricFromDraft,
  collectGradingRubricWarnings,
  createEmptyRubricScoringPoint,
  createEmptyRubricSubQuestion,
  hasRubricContent,
  normalizeGradingRubric,
  normalizeGradingRubricDraft,
  splitRubricAliases,
  summarizeRubricVersion
} from '../../utils/gradingRubric'

export function useAuthoringRubricModel({
  auth,
  draftModel,
  clearFeedback,
  setMessage,
  handleAuthFailure
}) {
  const generatingRubric = ref(false)
  const gradingRubricDebug = ref(null)
  const gradingRubricReviewWarnings = ref([])

  const publishedRubric = computed({
    get: () => normalizeGradingRubric(draftModel.form.gradingRubric, 'published', { questionType: draftModel.form.questionType }),
    set: (value) => {
      draftModel.form.gradingRubric = normalizeGradingRubric(value, 'published', { questionType: draftModel.form.questionType })
    }
  })
  const draftRubric = computed({
    get: () => normalizeGradingRubricDraft(draftModel.form.gradingRubricDraft, { questionType: draftModel.form.questionType }),
    set: (value) => {
      draftModel.form.gradingRubricDraft = normalizeGradingRubricDraft(value, { questionType: draftModel.form.questionType })
    }
  })
  const gradingRubricWarnings = computed(() => (
    draftModel.isChoice ? [] : collectGradingRubricWarnings(draftModel.form.gradingRubricDraft, { questionType: draftModel.form.questionType })
  ))
  const draftCompletenessWarnings = computed(() => collectGradingRubricWarnings(draftRubric.value, { questionType: draftModel.form.questionType }))
  const isEssayMode = computed(() => (
    draftModel.form.questionType === 'essay' ||
    String(draftRubric.value?.templateKey || '').trim() === ESSAY_RUBRIC_TEMPLATE_KEY ||
    String(publishedRubric.value?.templateKey || '').trim() === ESSAY_RUBRIC_TEMPLATE_KEY
  ))
  const isBlankMode = computed(() => draftModel.isBlank)
  const hasPublishedContent = computed(() => hasRubricContent(publishedRubric.value, { questionType: draftModel.form.questionType }))
  const hasDraftContent = computed(() => hasRubricContent(draftRubric.value, { questionType: draftModel.form.questionType }))
  const publishedSummary = computed(() => summarize(publishedRubric.value, 'published'))
  const draftSummary = computed(() => summarize(draftRubric.value, 'draft'))

  function clearRubricArtifacts() {
    gradingRubricDebug.value = null
    gradingRubricReviewWarnings.value = []
  }

  function setAliasList(target, field, nextValue) {
    target[field] = splitRubricAliases(nextValue)
  }

  function setIndexList(target, field, nextValue) {
    target[field] = String(nextValue || '')
      .split(/[\n,，;；]+/)
      .map((item) => Number(item))
      .filter((value, index, list) => Number.isInteger(value) && value > 0 && list.indexOf(value) === index)
  }

  function syncDraftTotalScore() {
    const normalizedDraft = normalizeGradingRubricDraft(draftRubric.value, { questionType: draftModel.form.questionType })
    if (isBlankMode.value) {
      normalizedDraft.totalScore = 0
      draftRubric.value = normalizedDraft
      return
    }
    const sumScore = normalizedDraft.subQuestions.reduce((total, item) => total + Number(item.maxScore || 0), 0)
    normalizedDraft.totalScore = Number(sumScore.toFixed(2))
    if (isEssayMode.value) {
      const dimensions = Array.isArray(normalizedDraft?.extension?.dimensions) ? normalizedDraft.extension.dimensions : []
      normalizedDraft.extension = {
        ...(normalizedDraft.extension || {}),
        dimensions: dimensions.map((dimension, index) => ({
          ...dimension,
          maxScore: Number(normalizedDraft.subQuestions[index]?.maxScore || 0)
        }))
      }
    }
    draftRubric.value = normalizedDraft
  }

  function addRubricSubQuestion(questionType = 'reasoning') {
    const normalizedDraft = normalizeGradingRubricDraft(draftRubric.value, { questionType: draftModel.form.questionType })
    normalizedDraft.subQuestions.push(createEmptyRubricSubQuestion(normalizedDraft.subQuestions.length + 1, questionType))
    draftRubric.value = normalizedDraft
    syncDraftTotalScore()
  }

  function removeRubricSubQuestion(index) {
    const normalizedDraft = normalizeGradingRubricDraft(draftRubric.value, { questionType: draftModel.form.questionType })
    normalizedDraft.subQuestions.splice(index, 1)
    draftRubric.value = normalizedDraft
    syncDraftTotalScore()
  }

  function addScoringPoint(item) {
    item.scoringPoints = Array.isArray(item.scoringPoints) ? item.scoringPoints : []
    item.scoringPoints.push(createEmptyRubricScoringPoint())
  }

  function removeScoringPoint(item, index) {
    item.scoringPoints = Array.isArray(item.scoringPoints) ? item.scoringPoints : []
    item.scoringPoints.splice(index, 1)
  }

  function formatDebug(debugData) {
    if (!debugData) return ''
    return JSON.stringify(debugData, null, 2)
  }

  function summarize(rawValue, fallback = 'published') {
    return summarizeRubricVersion(
      fallback === 'draft'
        ? normalizeGradingRubricDraft(rawValue, { questionType: draftModel.form.questionType })
        : normalizeGradingRubric(rawValue, 'published', { questionType: draftModel.form.questionType }),
      { questionType: draftModel.form.questionType }
    )
  }

  function formatStatus(summary) {
    if (summary.status === 'published' && summary.hasContent) return '已发布'
    if (summary.status === 'draft' && summary.hasContent) return '待审核'
    return '未生成'
  }

  function joinLineValues(values) {
    return Array.isArray(values) ? values.join('\n') : ''
  }

  function setEssayTextList(target, key, nextValue) {
    const extension = target?.extension && typeof target.extension === 'object' ? target.extension : {}
    target.extension = {
      ...extension,
      [key]: splitRubricAliases(nextValue)
    }
  }

  function setEssayExpectedSections(target, nextValue) {
    const extension = target?.extension && typeof target.extension === 'object' ? target.extension : {}
    const outline = extension?.outline && typeof extension.outline === 'object' ? extension.outline : {}
    target.extension = {
      ...extension,
      outline: {
        ...outline,
        expectedSections: splitRubricAliases(nextValue)
      }
    }
  }

  async function generateGradingRubric() {
    clearFeedback()
    if (!draftModel.hasDraftExam) {
      setMessage('error', '请选择考试')
      return
    }
    if (isBlankMode.value) {
      setMessage('error', '填空题不支持 AI 生成评分依据。')
      return
    }
    if (draftModel.isChoice) {
      setMessage('error', '只有主观题支持生成评分依据。')
      return
    }
    generatingRubric.value = true
    try {
      const response = await generateGradingRubricDraft(draftModel.buildPayload(), auth.accessToken.value)
      draftModel.setSubQuestionsFromItems(response?.subQuestions)
      draftRubric.value = normalizeGradingRubricDraft(response?.gradingRubricDraft, { questionType: draftModel.form.questionType })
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
    publishedRubric.value = buildPublishedRubricFromDraft(draftRubric.value, 'admin', { questionType: draftModel.form.questionType })
    setMessage('success', '评分依据草稿已转为当前正式版，请继续保存或发布题目。')
  }

  return reactive({
    generatingRubric,
    gradingRubricDebug,
    gradingRubricReviewWarnings,
    gradingRubricWarnings,
    publishedRubric,
    draftRubric,
    publishedSummary,
    draftSummary,
    draftCompletenessWarnings,
    isEssayMode,
    isBlankMode,
    hasPublishedContent,
    hasDraftContent,
    formatDebug,
    formatStatus,
    clearRubricArtifacts,
    setAliasList,
    setIndexList,
    syncDraftTotalScore,
    addRubricSubQuestion,
    removeRubricSubQuestion,
    addScoringPoint,
    removeScoringPoint,
    joinLineValues,
    setEssayTextList,
    setEssayExpectedSections,
    generateGradingRubric,
    publishGradingRubricDraft
  })
}
