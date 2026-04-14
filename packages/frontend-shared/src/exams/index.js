import examConfigDocument from '../../../../config/exams/index.json'

function normalizeToken(value) {
  return String(value || '').trim()
}

const WORKSPACE_CARD_ICON_KEYS = new Set(['cpu-core', 'finance-graph', 'book-sprout', 'target-growth'])
const WORKSPACE_CARD_ACCENT_TONES = new Set(['blue', 'indigo', 'teal', 'orange'])

function normalizeDefinition(input = {}) {
  const code = normalizeToken(input.code)
  const name = normalizeToken(input.name)
  const workspaceCardInput =
    typeof input.workspaceCard === 'object' && input.workspaceCard ? input.workspaceCard : {}
  const workspaceCard = {
    title: normalizeToken(workspaceCardInput.title),
    subtitle: normalizeToken(workspaceCardInput.subtitle),
    iconKey: normalizeToken(workspaceCardInput.iconKey),
    accentTone: normalizeToken(workspaceCardInput.accentTone),
    categoryKey: normalizeToken(workspaceCardInput.categoryKey),
    categoryLabel: normalizeToken(workspaceCardInput.categoryLabel),
    searchAliases: (Array.isArray(workspaceCardInput.searchAliases) ? workspaceCardInput.searchAliases : [])
      .map((item) => normalizeToken(item))
      .filter(Boolean)
  }
  const standardDurationMinutes = Number(input.standardDurationMinutes || 0)
  const totalScore = Number(input.totalScore || 0)
  const sections = (Array.isArray(input.sections) ? input.sections : [])
    .map((section) => ({
      code: normalizeToken(section?.code),
      label: normalizeToken(section?.label),
      order: Number(section?.order || 0),
      knowledgeTaxonomyKey: normalizeToken(section?.knowledgeTaxonomyKey)
    }))
    .filter((section) => section.code && section.label)
    .sort((left, right) => left.order - right.order || left.code.localeCompare(right.code))
  const questionTypes = (Array.isArray(input.questionTypes) ? input.questionTypes : [])
    .map((questionType) => ({
      code: normalizeToken(questionType?.code),
      label: normalizeToken(questionType?.label),
      allowedAnswerTypes: (Array.isArray(questionType?.allowedAnswerTypes) ? questionType.allowedAnswerTypes : [])
        .map((item) => normalizeToken(item))
        .filter(Boolean),
      allowedSections: (Array.isArray(questionType?.allowedSections) ? questionType.allowedSections : [])
        .map((item) => normalizeToken(item))
        .filter(Boolean)
    }))
    .filter((questionType) => questionType.code && questionType.label)

  if (!code || !name) {
    throw new Error('Exam config item must define code and name')
  }
  if (
    !workspaceCard.title ||
    !workspaceCard.subtitle ||
    !workspaceCard.iconKey ||
    !workspaceCard.accentTone ||
    !workspaceCard.categoryKey ||
    !workspaceCard.categoryLabel ||
    !workspaceCard.searchAliases.length
  ) {
    throw new Error(`Exam ${code} must define a complete workspaceCard`)
  }
  if (!WORKSPACE_CARD_ICON_KEYS.has(workspaceCard.iconKey)) {
    throw new Error(`Exam ${code} must define a supported workspaceCard.iconKey`)
  }
  if (!WORKSPACE_CARD_ACCENT_TONES.has(workspaceCard.accentTone)) {
    throw new Error(`Exam ${code} must define a supported workspaceCard.accentTone`)
  }
  if (!Number.isFinite(standardDurationMinutes) || standardDurationMinutes <= 0) {
    throw new Error(`Exam ${code} must define a positive standardDurationMinutes`)
  }
  if (!Number.isFinite(totalScore) || totalScore <= 0) {
    throw new Error(`Exam ${code} must define a positive totalScore`)
  }
  if (!sections.length) {
    throw new Error(`Exam ${code} must define at least one section`)
  }
  if (!questionTypes.length) {
    throw new Error(`Exam ${code} must define at least one questionType`)
  }

  return {
    code,
    name,
    workspaceCard,
    standardDurationMinutes,
    totalScore,
    sections,
    questionTypes,
    durationPolicy: typeof input.durationPolicy === 'object' && input.durationPolicy ? { ...input.durationPolicy } : {}
  }
}

const examDefinitions = Object.freeze(
  (Array.isArray(examConfigDocument?.exams) ? examConfigDocument.exams : []).map(normalizeDefinition)
)
const examMap = new Map(examDefinitions.map((definition) => [definition.code, definition]))

if (!examDefinitions.length) {
  throw new Error('Exam config must define at least one exam')
}

export function listExamDefinitions() {
  return examDefinitions
}

export function getExamDefinition(examCode) {
  return examMap.get(normalizeToken(examCode)) || null
}

export function isValidExamCode(examCode) {
  return Boolean(getExamDefinition(examCode))
}

export function requireExamDefinition(examCode) {
  const definition = getExamDefinition(examCode)
  if (!definition) {
    throw new Error(`Unknown examCode: ${normalizeToken(examCode) || '<empty>'}`)
  }
  return definition
}

export function listExamSections(examCode) {
  return requireExamDefinition(examCode).sections
}

export function getExamSectionDefinition(examCode, sectionCode) {
  const normalizedSectionCode = normalizeToken(sectionCode)
  return requireExamDefinition(examCode).sections.find((section) => section.code === normalizedSectionCode) || null
}

export function getExamQuestionTypeDefinition(examCode, questionTypeCode) {
  const normalizedQuestionTypeCode = normalizeToken(questionTypeCode)
  return requireExamDefinition(examCode).questionTypes.find(
    (questionType) => questionType.code === normalizedQuestionTypeCode
  ) || null
}
