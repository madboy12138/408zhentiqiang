import questionTaxonomyDocument from '../../../../config/domain/question_taxonomy.json'

function normalizeToken(value) {
  return String(value || '').trim().toLowerCase()
}

const uiTypes = new Set(['choice', 'subjective', 'blank', 'unsupported'])

function normalizeDefinition(input = {}) {
  const code = normalizeToken(input.code)
  const uiType = normalizeToken(input.uiType)
  if (!code || !uiTypes.has(uiType) || uiType === 'unsupported') {
    throw new Error(`Question taxonomy definition is invalid: ${code || '<empty>'}`)
  }
  return {
    code,
    uiType,
    defaultScorerKey: String(input.defaultScorerKey || '').trim(),
    defaultResultViewKey: String(input.defaultResultViewKey || '').trim(),
    defaultRubricTemplateKey: String(input.defaultRubricTemplateKey || '').trim(),
    defaultRubricVersion: String(input.defaultRubricVersion || '').trim(),
    rubricRequired: Boolean(input.rubricRequired)
  }
}

const taxonomyDefinitions = Object.freeze(
  (Array.isArray(questionTaxonomyDocument?.definitions) ? questionTaxonomyDocument.definitions : []).map(normalizeDefinition)
)
const taxonomyDefinitionMap = new Map(taxonomyDefinitions.map((definition) => [definition.code, definition]))

if (!taxonomyDefinitions.length) {
  throw new Error('Question taxonomy config must define at least one question type')
}

export function listQuestionTaxonomyDefinitions() {
  return taxonomyDefinitions
}

export function getQuestionTaxonomyDefinition(questionTypeCode) {
  return taxonomyDefinitionMap.get(normalizeToken(questionTypeCode)) || null
}

export function requireQuestionTaxonomyDefinition(questionTypeCode) {
  const definition = getQuestionTaxonomyDefinition(questionTypeCode)
  if (!definition) {
    throw new Error(`Unknown question taxonomy code: ${normalizeToken(questionTypeCode) || '<empty>'}`)
  }
  return definition
}

export function resolveQuestionUiType(input = {}) {
  const questionTypeCode = normalizeToken(input?.questionTypeCode || input?.questionType)
  if (taxonomyDefinitionMap.has(questionTypeCode)) {
    return taxonomyDefinitionMap.get(questionTypeCode).uiType
  }

  return 'unsupported'
}
