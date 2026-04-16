import rubricContractDocument from '../../../../config/domain/rubric_contract.json'

function normalizeToken(value) {
  return String(value || '').trim()
}

function normalizeTemplate(input = {}) {
  return {
    templateKey: normalizeToken(input.templateKey),
    version: normalizeToken(input.version),
    label: normalizeToken(input.label),
    status: normalizeToken(input.status),
    baseSchema: typeof input.baseSchema === 'object' && input.baseSchema ? { ...input.baseSchema } : {},
    extensionSchema: typeof input.extensionSchema === 'object' && input.extensionSchema ? { ...input.extensionSchema } : {}
  }
}

export const RUBRIC_STRICTNESS = Object.freeze(
  (Array.isArray(rubricContractDocument?.strictness) ? rubricContractDocument.strictness : [])
    .map((item) => normalizeToken(item))
    .filter(Boolean)
)
export const RUBRIC_STATUS = Object.freeze(
  (Array.isArray(rubricContractDocument?.status) ? rubricContractDocument.status : [])
    .map((item) => normalizeToken(item))
    .filter(Boolean)
)
export const RUBRIC_PARTIAL_POLICIES = Object.freeze(
  (Array.isArray(rubricContractDocument?.partialPolicies) ? rubricContractDocument.partialPolicies : [])
    .map((item) => normalizeToken(item))
    .filter(Boolean)
)

export const SUBJECTIVE_RUBRIC_TEMPLATE_KEY = normalizeToken(rubricContractDocument?.generic?.templateKey)
export const SUBJECTIVE_RUBRIC_TEMPLATE_VERSION = normalizeToken(rubricContractDocument?.generic?.templateVersion)
export const ESSAY_RUBRIC_TEMPLATE_KEY = normalizeToken(rubricContractDocument?.essay?.templateKey)
export const ESSAY_RUBRIC_TEMPLATE_VERSION = normalizeToken(rubricContractDocument?.essay?.templateVersion)
export const BLANK_RUBRIC_TEMPLATE_KEY = normalizeToken(rubricContractDocument?.blank?.templateKey)
export const BLANK_RUBRIC_TEMPLATE_VERSION = normalizeToken(rubricContractDocument?.blank?.templateVersion)
export const ESSAY_DIMENSIONS = Object.freeze(
  (Array.isArray(rubricContractDocument?.essay?.dimensions) ? rubricContractDocument.essay.dimensions : []).map((item) => ({
    key: normalizeToken(item?.key),
    label: normalizeToken(item?.label),
    maxScore: Number(item?.maxScore || 0)
  }))
)

const rubricTemplates = Object.freeze(
  (Array.isArray(rubricContractDocument?.templates) ? rubricContractDocument.templates : []).map(normalizeTemplate)
)
const rubricTemplateMap = new Map(rubricTemplates.map((template) => [template.templateKey, template]))

export function listRubricTemplateDefinitions() {
  return rubricTemplates
}

export function getRubricTemplateDefinition(templateKey) {
  return rubricTemplateMap.get(normalizeToken(templateKey)) || null
}
