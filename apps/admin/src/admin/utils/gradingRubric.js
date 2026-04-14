export const RUBRIC_STRICTNESS = ['strict', 'normal', 'loose']
export const RUBRIC_STATUS = ['draft', 'published']
export const RUBRIC_PARTIAL_POLICIES = ['allow_partial', 'all_or_nothing', 'half_if_partial']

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

export function createEmptyGradingRubric(status = 'published') {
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

export function createEmptyGradingRubricDraft() {
  return {
    ...createEmptyGradingRubric('draft'),
    updatedBy: 'ai'
  }
}

export function splitRubricAliases(rawValue) {
  return normalizeTextList(rawValue)
}

export function joinRubricAliases(values) {
  return normalizeTextList(values).join(', ')
}

export function normalizeGradingRubric(rawValue, fallbackStatus = 'published') {
  if (!rawValue || typeof rawValue !== 'object') {
    return createEmptyGradingRubric(fallbackStatus)
  }

  const sourceSubQuestions = Array.isArray(rawValue.subQuestions) ? rawValue.subQuestions : []
  const subQuestions = sourceSubQuestions.map((item, index) => {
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

  const sumScore = subQuestions.reduce((total, item) => total + normalizeScore(item.maxScore, 0), 0)
  const totalScore = normalizeScore(rawValue.totalScore, 0) || Number(sumScore.toFixed(2))

  return {
    templateKey: String(rawValue.templateKey || ''),
    templateVersion: String(rawValue.templateVersion || ''),
    version: String(rawValue.version || 'v2'),
    status: normalizeStatus(rawValue.status, fallbackStatus),
    updatedBy: String(rawValue.updatedBy || ''),
    updatedAt: String(rawValue.updatedAt || ''),
    totalScore,
    subQuestions,
    extension: rawValue?.extension && typeof rawValue.extension === 'object' ? { ...rawValue.extension } : {}
  }
}

export function normalizeGradingRubricDraft(rawValue) {
  const rubric = normalizeGradingRubric(rawValue, 'draft')
  return {
    ...rubric,
    status: 'draft',
    updatedBy: rubric.updatedBy || 'ai'
  }
}

export function collectGradingRubricWarnings(rawValue) {
  const rubric = normalizeGradingRubric(rawValue, rawValue?.status === 'draft' ? 'draft' : 'published')
  const warnings = []

  if (!rubric.subQuestions.length) {
    warnings.push(rubric.status === 'draft' ? '当前还没有评分依据草稿。' : '当前还没有正式评分依据。')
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

export function buildPublishedRubricFromDraft(rawValue, updatedBy = 'admin') {
  const draft = normalizeGradingRubricDraft(rawValue)
  return {
    ...draft,
    status: 'published',
    updatedBy,
    updatedAt: new Date().toISOString()
  }
}

export function summarizeRubricVersion(rawValue) {
  const rubric = normalizeGradingRubric(rawValue, rawValue?.status === 'draft' ? 'draft' : 'published')
  return {
    status: rubric.status,
    totalScore: rubric.totalScore,
    subQuestionCount: rubric.subQuestions.length,
    updatedBy: rubric.updatedBy,
    updatedAt: rubric.updatedAt
  }
}
