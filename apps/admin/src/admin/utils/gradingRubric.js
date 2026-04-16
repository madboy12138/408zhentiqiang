import {
  BLANK_RUBRIC_TEMPLATE_KEY,
  BLANK_RUBRIC_TEMPLATE_VERSION,
  ESSAY_DIMENSIONS,
  ESSAY_RUBRIC_TEMPLATE_KEY,
  ESSAY_RUBRIC_TEMPLATE_VERSION,
  RUBRIC_PARTIAL_POLICIES,
  RUBRIC_STATUS,
  RUBRIC_STRICTNESS
} from '@408zhentiqiang/frontend-shared/domain/rubric'

export {
  BLANK_RUBRIC_TEMPLATE_KEY,
  BLANK_RUBRIC_TEMPLATE_VERSION,
  ESSAY_DIMENSIONS,
  ESSAY_RUBRIC_TEMPLATE_KEY,
  ESSAY_RUBRIC_TEMPLATE_VERSION,
  RUBRIC_PARTIAL_POLICIES,
  RUBRIC_STATUS,
  RUBRIC_STRICTNESS
}

export const BLANK_FORMULA_INPUT_MODE = 'formula_editor'
export const BLANK_FORMULA_NORMALIZATION_PROFILE = 'formula_latex_v1'

function normalizeScore(rawValue, fallback = 0) {
  const value = Number(rawValue)
  if (!Number.isFinite(value)) return fallback
  return Math.max(0, Number(value.toFixed(2)))
}

function normalizeTextList(rawValue) {
  if (Array.isArray(rawValue)) {
    return rawValue.map((item) => String(item || '').trim()).filter(Boolean)
  }
  return String(rawValue || '')
    .split(/[\n,，;；]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function normalizeIndexList(rawValue) {
  if (!Array.isArray(rawValue)) return []
  return rawValue
    .map((item) => Number(item))
    .filter((value, index, list) => Number.isInteger(value) && value > 0 && list.indexOf(value) === index)
}

function normalizeBoolean(rawValue, fallback = false) {
  if (typeof rawValue === 'boolean') return rawValue
  if (typeof rawValue === 'number') return Boolean(rawValue)
  const text = String(rawValue || '').trim().toLowerCase()
  if (['1', 'true', 'yes', 'y', 'on'].includes(text)) return true
  if (['0', 'false', 'no', 'n', 'off'].includes(text)) return false
  return fallback
}

function normalizePartialPolicy(rawValue, fallback = 'allow_partial') {
  const value = String(rawValue || fallback).trim()
  return RUBRIC_PARTIAL_POLICIES.includes(value) ? value : fallback
}

function normalizeStatus(rawValue, fallback = 'published') {
  const value = String(rawValue || fallback).trim()
  return RUBRIC_STATUS.includes(value) ? value : fallback
}

function cloneEssayDimensions() {
  return ESSAY_DIMENSIONS.map((item) => ({ ...item }))
}

function createEmptyEssayExtension() {
  return {
    dimensions: cloneEssayDimensions(),
    styleNotes: [],
    outline: {
      expectedSections: []
    }
  }
}

function createEmptyBlankExtension() {
  return {
    inputMode: BLANK_FORMULA_INPUT_MODE,
    normalizationProfile: BLANK_FORMULA_NORMALIZATION_PROFILE,
    correctAnswer: '',
    acceptedAliases: [],
    gradingNotes: ''
  }
}

function createDependencyFields(overrides = {}) {
  return {
    requires: normalizeTextList(overrides.requires),
    blocking: normalizeBoolean(overrides.blocking, false),
    partialPolicy: normalizePartialPolicy(overrides.partialPolicy, 'allow_partial')
  }
}

export function createEmptyRubricScoringPoint() {
  return {
    title: '',
    maxScore: 1,
    description: '',
    acceptableAliases: [],
    deductionNotes: '',
    strictness: 'normal',
    ...createDependencyFields()
  }
}

export function createEmptyRubricSubQuestion(index = 1, questionType = 'reasoning') {
  return {
    label: `(${index})`,
    prompt: '',
    questionType,
    maxScore: 0,
    sourceQuestionLabels: [`(${index})`],
    sourceQuestionIndexes: [index],
    ...createDependencyFields({
      partialPolicy: questionType === 'result' ? 'all_or_nothing' : 'allow_partial'
    }),
    resultAnswer: '',
    resultAliases: [],
    resultGradingNotes: '',
    scoringPoints: questionType === 'reasoning' ? [createEmptyRubricScoringPoint()] : []
  }
}

function createEssayRubricSubQuestion(dimension, overrides = {}) {
  return {
    label: dimension.label,
    prompt: '',
    questionType: 'reasoning',
    maxScore: normalizeScore(overrides.maxScore, dimension.maxScore),
    sourceQuestionLabels: ['(1)'],
    sourceQuestionIndexes: [1],
    ...createDependencyFields({
      requires: overrides.requires,
      blocking: overrides.blocking,
      partialPolicy: 'allow_partial'
    }),
    resultAnswer: '',
    resultAliases: [],
    resultGradingNotes: '',
    scoringPoints: Array.isArray(overrides.scoringPoints) && overrides.scoringPoints.length
      ? overrides.scoringPoints
      : [createEmptyRubricScoringPoint()]
  }
}

function isEssayQuestionType(questionType) {
  return String(questionType || '').trim() === 'essay'
}

export function isBlankQuestionType(questionType) {
  return String(questionType || '').trim() === 'blank'
}

function isEssayRubric(rawValue, questionType = '') {
  if (isEssayQuestionType(questionType)) return true
  return String(rawValue?.templateKey || '').trim() === ESSAY_RUBRIC_TEMPLATE_KEY
}

export function isBlankRubric(rawValue, questionType = '') {
  if (isBlankQuestionType(questionType)) return true
  return String(rawValue?.templateKey || '').trim() === BLANK_RUBRIC_TEMPLATE_KEY
}

function normalizeBlankExtension(rawValue) {
  const extension = rawValue?.extension && typeof rawValue.extension === 'object' ? rawValue.extension : {}
  const correctAnswer = String(extension.correctAnswer || '').trim()
  const acceptedAliases = normalizeTextList(extension.acceptedAliases)
    .filter((item) => item !== correctAnswer)
    .filter((item, index, list) => item && list.indexOf(item) === index)
  return {
    inputMode: BLANK_FORMULA_INPUT_MODE,
    normalizationProfile: BLANK_FORMULA_NORMALIZATION_PROFILE,
    correctAnswer,
    acceptedAliases,
    gradingNotes: String(extension.gradingNotes || '').trim()
  }
}

export function createEmptyGradingRubric(status = 'published', options = {}) {
  if (isBlankQuestionType(options?.questionType) || String(options?.templateKey || '').trim() === BLANK_RUBRIC_TEMPLATE_KEY) {
    return {
      templateKey: BLANK_RUBRIC_TEMPLATE_KEY,
      templateVersion: BLANK_RUBRIC_TEMPLATE_VERSION,
      version: BLANK_RUBRIC_TEMPLATE_VERSION || 'v1',
      status: normalizeStatus(status, 'published'),
      updatedBy: '',
      updatedAt: '',
      totalScore: 0,
      subQuestions: [],
      extension: createEmptyBlankExtension()
    }
  }
  if (isEssayQuestionType(options?.questionType) || String(options?.templateKey || '').trim() === ESSAY_RUBRIC_TEMPLATE_KEY) {
    const extension = createEmptyEssayExtension()
    const subQuestions = extension.dimensions.map((item) => createEssayRubricSubQuestion(item))
    return {
      templateKey: ESSAY_RUBRIC_TEMPLATE_KEY,
      templateVersion: ESSAY_RUBRIC_TEMPLATE_VERSION,
      version: 'v2',
      status: normalizeStatus(status, 'published'),
      updatedBy: '',
      updatedAt: '',
      totalScore: subQuestions.reduce((total, item) => total + normalizeScore(item.maxScore, 0), 0),
      subQuestions,
      extension
    }
  }
  return {
    templateKey: '',
    templateVersion: '',
    version: 'v2',
    status: normalizeStatus(status, 'published'),
    updatedBy: '',
    updatedAt: '',
    totalScore: 0,
    subQuestions: [],
    extension: {}
  }
}

export function createEmptyGradingRubricDraft(options = {}) {
  return {
    ...createEmptyGradingRubric('draft', options),
    updatedBy: 'ai'
  }
}

export function splitRubricAliases(rawValue) {
  return normalizeTextList(rawValue)
}

export function joinRubricAliases(values) {
  return normalizeTextList(values).join(', ')
}

function normalizeEssayExtension(rawValue, subQuestions) {
  const sourceExtension = rawValue?.extension && typeof rawValue.extension === 'object' ? rawValue.extension : {}
  const rawDimensions = Array.isArray(sourceExtension.dimensions) ? sourceExtension.dimensions : []
  const rawDimensionMap = new Map(
    rawDimensions
      .filter((item) => item && typeof item === 'object')
      .map((item) => [String(item.key || '').trim(), item])
      .filter(([key]) => key)
  )

  return {
    dimensions: ESSAY_DIMENSIONS.map((dimension, index) => {
      const rawDimension = rawDimensionMap.get(dimension.key) || {}
      return {
        key: dimension.key,
        label: dimension.label,
        maxScore: normalizeScore(rawDimension.maxScore, subQuestions[index]?.maxScore ?? dimension.maxScore)
      }
    }),
    styleNotes: normalizeTextList(sourceExtension.styleNotes),
    outline: {
      expectedSections: normalizeTextList(sourceExtension?.outline?.expectedSections)
    }
  }
}

function normalizeGenericSubQuestions(sourceSubQuestions) {
  return sourceSubQuestions.map((item, index) => {
    const questionType = item?.questionType === 'result' ? 'result' : 'reasoning'
    const scoringPoints = Array.isArray(item?.scoringPoints)
      ? item.scoringPoints.map((point) => ({
          title: String(point?.title || ''),
          maxScore: normalizeScore(point?.maxScore, 0),
          description: String(point?.description || ''),
          acceptableAliases: normalizeTextList(point?.acceptableAliases),
          deductionNotes: String(point?.deductionNotes || ''),
          strictness: RUBRIC_STRICTNESS.includes(point?.strictness) ? point.strictness : 'normal',
          ...createDependencyFields(point || {})
        }))
      : []

    return {
      label: String(item?.label || `(${index + 1})`),
      prompt: String(item?.prompt || ''),
      questionType,
      maxScore: normalizeScore(item?.maxScore, 0),
      sourceQuestionLabels: normalizeTextList(item?.sourceQuestionLabels),
      sourceQuestionIndexes: normalizeIndexList(item?.sourceQuestionIndexes),
      ...createDependencyFields({
        requires: item?.requires,
        blocking: item?.blocking,
        partialPolicy: item?.partialPolicy || (questionType === 'result' ? 'all_or_nothing' : 'allow_partial')
      }),
      resultAnswer: String(item?.resultAnswer || ''),
      resultAliases: normalizeTextList(item?.resultAliases),
      resultGradingNotes: String(item?.resultGradingNotes || ''),
      scoringPoints: questionType === 'reasoning' ? scoringPoints : []
    }
  })
}

function normalizeEssaySubQuestions(sourceSubQuestions) {
  const normalizedSource = normalizeGenericSubQuestions(sourceSubQuestions)
  const hasExistingItems = normalizedSource.length > 0
  return ESSAY_DIMENSIONS.map((dimension, index) => {
    const item = normalizedSource[index] || normalizedSource.find((entry) => entry.label === dimension.label) || {}
    const scoringPoints = Array.isArray(item.scoringPoints) && item.scoringPoints.length
      ? item.scoringPoints
      : [createEmptyRubricScoringPoint()]
    const fallbackScore = Object.keys(item).length ? (item.maxScore ?? dimension.maxScore) : (hasExistingItems ? 0 : dimension.maxScore)
    return {
      ...createEssayRubricSubQuestion(dimension, {
        maxScore: fallbackScore,
        scoringPoints,
        requires: item.requires,
        blocking: item.blocking
      }),
      prompt: String(item.prompt || ''),
      scoringPoints
    }
  })
}

function hasMeaningfulRubricContent(rubric) {
  if (isBlankRubric(rubric)) {
    return Boolean(String(rubric?.extension?.correctAnswer || '').trim())
  }
  const items = Array.isArray(rubric?.subQuestions) ? rubric.subQuestions : []
  return items.some((item) => {
    if (String(item?.prompt || '').trim()) return true
    if (String(item?.resultAnswer || '').trim()) return true
    if (Array.isArray(item?.scoringPoints)) {
      return item.scoringPoints.some((point) => String(point?.title || '').trim() || String(point?.description || '').trim())
    }
    return false
  })
}

export function normalizeGradingRubric(rawValue, fallbackStatus = 'published', options = {}) {
  if (!rawValue || typeof rawValue !== 'object') {
    return createEmptyGradingRubric(fallbackStatus, options)
  }

  const blankMode = isBlankRubric(rawValue, options?.questionType)
  if (blankMode) {
    return {
      templateKey: BLANK_RUBRIC_TEMPLATE_KEY,
      templateVersion: BLANK_RUBRIC_TEMPLATE_VERSION,
      version: String(rawValue.version || BLANK_RUBRIC_TEMPLATE_VERSION || 'v1'),
      status: normalizeStatus(rawValue.status, fallbackStatus),
      updatedBy: String(rawValue.updatedBy || ''),
      updatedAt: String(rawValue.updatedAt || ''),
      totalScore: 0,
      subQuestions: [],
      extension: normalizeBlankExtension(rawValue)
    }
  }

  const sourceSubQuestions = Array.isArray(rawValue.subQuestions) ? rawValue.subQuestions : []
  const essayMode = isEssayRubric(rawValue, options?.questionType)
  const subQuestions = essayMode ? normalizeEssaySubQuestions(sourceSubQuestions) : normalizeGenericSubQuestions(sourceSubQuestions)

  const sumScore = subQuestions.reduce((total, item) => total + normalizeScore(item.maxScore, 0), 0)
  const totalScore = normalizeScore(rawValue.totalScore, 0) || Number(sumScore.toFixed(2))
  const templateKey = essayMode ? ESSAY_RUBRIC_TEMPLATE_KEY : String(rawValue.templateKey || '')
  const templateVersion = essayMode ? 'v1' : String(rawValue.templateVersion || '')

  return {
    templateKey,
    templateVersion,
    version: String(rawValue.version || 'v2'),
    status: normalizeStatus(rawValue.status, fallbackStatus),
    updatedBy: String(rawValue.updatedBy || ''),
    updatedAt: String(rawValue.updatedAt || ''),
    totalScore,
    subQuestions,
    extension: essayMode
      ? normalizeEssayExtension(rawValue, subQuestions)
      : rawValue?.extension && typeof rawValue.extension === 'object' ? { ...rawValue.extension } : {}
  }
}

export function normalizeGradingRubricDraft(rawValue, options = {}) {
  const rubric = normalizeGradingRubric(rawValue, 'draft', options)
  return {
    ...rubric,
    status: 'draft',
    updatedBy: rubric.updatedBy || 'ai'
  }
}

export function hasRubricContent(rawValue, options = {}) {
  return hasMeaningfulRubricContent(
    normalizeGradingRubric(rawValue, rawValue?.status === 'draft' ? 'draft' : 'published', options)
  )
}

export function collectGradingRubricWarnings(rawValue, options = {}) {
  const rubric = normalizeGradingRubric(rawValue, rawValue?.status === 'draft' ? 'draft' : 'published', options)
  const warnings = []

  if (!hasMeaningfulRubricContent(rubric)) {
    warnings.push(rubric.status === 'draft' ? '当前还没有评分依据草稿。' : '当前还没有正式评分依据。')
    return warnings
  }

  if (isBlankRubric(rubric, options?.questionType)) {
    if (!String(rubric?.extension?.correctAnswer || '').trim()) {
      warnings.push('请填写标准答案。')
    }
    if (String(rubric?.extension?.inputMode || '').trim() !== BLANK_FORMULA_INPUT_MODE) {
      warnings.push(`inputMode 必须为 ${BLANK_FORMULA_INPUT_MODE}。`)
    }
    if (String(rubric?.extension?.normalizationProfile || '').trim() !== BLANK_FORMULA_NORMALIZATION_PROFILE) {
      warnings.push(`normalizationProfile 必须为 ${BLANK_FORMULA_NORMALIZATION_PROFILE}。`)
    }
    if (!Array.isArray(rubric?.extension?.acceptedAliases)) {
      warnings.push('等价答案列表格式非法。')
    }
    return [...new Set(warnings)]
  }

  const sumScore = rubric.subQuestions.reduce((total, item) => total + normalizeScore(item.maxScore, 0), 0)
  if (rubric.totalScore <= 0) {
    warnings.push('评分依据总分尚未设置。')
  } else if (rubric.subQuestions.length && Math.abs(rubric.totalScore - sumScore) > 0.01) {
    warnings.push(`评分依据总分为 ${rubric.totalScore}，但各评分小项分值之和为 ${Number(sumScore.toFixed(2))}。`)
  }

  rubric.subQuestions.forEach((item) => {
    const label = item.label || '某个评分小项'
    if (!String(item.prompt || '').trim()) {
      warnings.push(`${label} 缺少评分小项说明。`)
    }
    if (normalizeScore(item.maxScore, 0) <= 0) {
      warnings.push(`${label} 分值必须大于 0。`)
    }
    if (!item.sourceQuestionLabels.length && !item.sourceQuestionIndexes.length) {
      warnings.push(`${label} 尚未关联展示小问。`)
    }
    if (item.questionType === 'result') {
      if (!String(item.resultAnswer || '').trim()) {
        warnings.push(`${label} 是结果型，但缺少标准结果。`)
      }
      return
    }

    if (!Array.isArray(item.scoringPoints) || !item.scoringPoints.length) {
      warnings.push(`${label} 是说理型，但还没有采分点。`)
      return
    }

    item.scoringPoints.forEach((point, index) => {
      if (!String(point?.title || '').trim() || !String(point?.description || '').trim()) {
        warnings.push(`${label} 的采分点 ${index + 1} 信息不完整。`)
      }
    })
  })

  return [...new Set(warnings)]
}

export function buildPublishedRubricFromDraft(rawValue, updatedBy = 'admin', options = {}) {
  const draft = normalizeGradingRubricDraft(rawValue, options)
  return {
    ...draft,
    status: 'published',
    updatedBy,
    updatedAt: new Date().toISOString()
  }
}

export function summarizeRubricVersion(rawValue, options = {}) {
  const rubric = normalizeGradingRubric(rawValue, rawValue?.status === 'draft' ? 'draft' : 'published', options)
  return {
    status: rubric.status,
    totalScore: rubric.totalScore,
    subQuestionCount: rubric.subQuestions.length,
    hasContent: hasMeaningfulRubricContent(rubric),
    isBlank: rubric.templateKey === BLANK_RUBRIC_TEMPLATE_KEY,
    isEssay: rubric.templateKey === ESSAY_RUBRIC_TEMPLATE_KEY,
    updatedBy: rubric.updatedBy,
    updatedAt: rubric.updatedAt
  }
}
