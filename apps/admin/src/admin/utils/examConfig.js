import {
  getExamDefinition,
  getExamQuestionTypeDefinition,
  isValidExamCode,
  listExamDefinitions,
  listExamSections
} from '@408zhentiqiang/frontend-shared/exams'

const answerTypeLabelMap = {
  single_choice: '单选',
  multiple_choice: '多选',
  formula_text: '公式填空',
  structured_text: '结构化文本',
  text: '文本'
}

function normalizeToken(value) {
  return String(value || '').trim()
}

export const ADMIN_EXAM_OPTIONS = Object.freeze(
  listExamDefinitions().map((definition) => ({
    value: definition.code,
    label: `${definition.code} · ${definition.name}`
  }))
)

export function normalizeExamCode(value) {
  const examCode = normalizeToken(Array.isArray(value) ? value[0] : value)
  return isValidExamCode(examCode) ? examCode : ''
}

export function getExamName(examCode) {
  return normalizeToken(getExamDefinition(examCode)?.name)
}

export function getSectionOptions(examCode) {
  const definition = getExamDefinition(examCode)
  if (!definition) return []
  return listExamSections(examCode).map((section) => ({
    value: section.code,
    label: section.label,
    knowledgeTaxonomyKey: normalizeToken(section.knowledgeTaxonomyKey)
  }))
}

export function getSectionLabel(examCode, sectionCode) {
  const normalizedSectionCode = normalizeToken(sectionCode)
  return getSectionOptions(examCode).find((section) => section.value === normalizedSectionCode)?.label || normalizedSectionCode
}

export function getSectionTaxonomyKey(examCode, sectionCode) {
  const normalizedSectionCode = normalizeToken(sectionCode)
  return (
    getSectionOptions(examCode).find((section) => section.value === normalizedSectionCode)?.knowledgeTaxonomyKey || ''
  )
}

export function getQuestionTypeOptions(examCode, sectionCode = '') {
  const definition = getExamDefinition(examCode)
  if (!definition) return []
  const normalizedSectionCode = normalizeToken(sectionCode)
  return definition.questionTypes
    .filter((questionType) => !normalizedSectionCode || questionType.allowedSections.includes(normalizedSectionCode))
    .map((questionType) => ({
      value: questionType.code,
      label: questionType.label,
      allowedAnswerTypes: [...questionType.allowedAnswerTypes],
      allowedSections: [...questionType.allowedSections]
    }))
}

export function getQuestionTypeLabel(examCode, questionTypeCode) {
  const normalizedQuestionTypeCode = normalizeToken(questionTypeCode)
  return (
    getQuestionTypeOptions(examCode).find((questionType) => questionType.value === normalizedQuestionTypeCode)?.label ||
    normalizedQuestionTypeCode
  )
}

export function getAnswerTypeOptions(examCode, questionTypeCode, sectionCode = '') {
  const definition = getExamDefinition(examCode)
  if (!definition) return []
  const normalizedQuestionTypeCode = normalizeToken(questionTypeCode)
  const normalizedSectionCode = normalizeToken(sectionCode)
  const questionType = getExamQuestionTypeDefinition(examCode, normalizedQuestionTypeCode)
  if (!questionType) return []
  if (normalizedSectionCode && !questionType.allowedSections.includes(normalizedSectionCode)) return []
  return questionType.allowedAnswerTypes.map((answerType) => ({
    value: answerType,
    label: answerTypeLabelMap[answerType] || answerType
  }))
}

export function getAnswerTypeLabel(answerType) {
  const normalizedAnswerType = normalizeToken(answerType)
  return answerTypeLabelMap[normalizedAnswerType] || normalizedAnswerType
}

export function answerTypeUsesOptions(answerType) {
  const normalizedAnswerType = normalizeToken(answerType)
  return normalizedAnswerType === 'single_choice' || normalizedAnswerType === 'multiple_choice'
}

export function answerTypeUsesFormula(answerType) {
  return normalizeToken(answerType) === 'formula_text'
}

export function createQuestionDraftDefaults(examCode) {
  const normalizedExamCode = normalizeExamCode(examCode)
  const section = normalizeToken(getSectionOptions(normalizedExamCode)[0]?.value)
  const questionType = normalizeToken(getQuestionTypeOptions(normalizedExamCode, section)[0]?.value)
  const answerType = normalizeToken(getAnswerTypeOptions(normalizedExamCode, questionType, section)[0]?.value)

  return {
    examCode: normalizedExamCode,
    section,
    questionType,
    answerType,
    score: 0
  }
}
