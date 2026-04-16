import workspaceCardDocument from '../../../../config/exams/workspace_cards.json'

function normalizeToken(value) {
  return String(value || '').trim()
}

export const WORKSPACE_CARD_ICON_KEYS = Object.freeze(['cpu-core', 'finance-graph', 'book-sprout', 'target-growth'])
export const WORKSPACE_CARD_ACCENT_TONES = Object.freeze(['blue', 'indigo', 'teal', 'orange'])
export const WORKSPACE_CARD_CATEGORY_KEYS = Object.freeze(['major', 'public'])
export const WORKSPACE_CARD_CATEGORY_LABELS = Object.freeze({
  major: '专业课',
  public: '公共课'
})
export const WORKSPACE_CARD_CATEGORIES = Object.freeze(
  WORKSPACE_CARD_CATEGORY_KEYS.map((key, order) => ({
    key,
    label: WORKSPACE_CARD_CATEGORY_LABELS[key],
    order
  }))
)

const supportedIconKeys = new Set(WORKSPACE_CARD_ICON_KEYS)
const supportedAccentTones = new Set(WORKSPACE_CARD_ACCENT_TONES)
const supportedCategoryKeys = new Set(WORKSPACE_CARD_CATEGORY_KEYS)

function normalizeWorkspaceCard(input = {}) {
  const examCode = normalizeToken(input.examCode)
  const title = normalizeToken(input.title)
  const subtitle = normalizeToken(input.subtitle)
  const iconKey = normalizeToken(input.iconKey)
  const accentTone = normalizeToken(input.accentTone)
  const categoryKey = normalizeToken(input.categoryKey)
  const categoryLabel = normalizeToken(input.categoryLabel)
  const searchAliases = (Array.isArray(input.searchAliases) ? input.searchAliases : [])
    .map((item) => normalizeToken(item))
    .filter(Boolean)

  if (!examCode) {
    throw new Error('Workspace card must define examCode')
  }
  if (!title || !subtitle || !iconKey || !accentTone || !categoryKey || !categoryLabel || !searchAliases.length) {
    throw new Error(`Exam ${examCode} must define a complete workspace card`)
  }
  if (!supportedIconKeys.has(iconKey)) {
    throw new Error(`Exam ${examCode} must define a supported workspace card icon`)
  }
  if (!supportedAccentTones.has(accentTone)) {
    throw new Error(`Exam ${examCode} must define a supported workspace card accent tone`)
  }
  if (!supportedCategoryKeys.has(categoryKey)) {
    throw new Error(`Exam ${examCode} must define a supported workspace card category`)
  }
  if (WORKSPACE_CARD_CATEGORY_LABELS[categoryKey] !== categoryLabel) {
    throw new Error(`Exam ${examCode} must use the canonical workspace card category label`)
  }

  return {
    examCode,
    title,
    subtitle,
    iconKey,
    accentTone,
    categoryKey,
    categoryLabel,
    searchAliases
  }
}

const workspaceCards = Object.freeze(
  (Array.isArray(workspaceCardDocument?.workspaceCards) ? workspaceCardDocument.workspaceCards : []).map(normalizeWorkspaceCard)
)
const workspaceCardMap = new Map(workspaceCards.map((definition) => [definition.examCode, definition]))

if (!workspaceCards.length) {
  throw new Error('Workspace card config must define at least one exam')
}

export function listExamWorkspaceCards() {
  return workspaceCards
}

export function listExamWorkspaceCategories() {
  return WORKSPACE_CARD_CATEGORIES
}

export function getExamWorkspaceCard(examCode) {
  return workspaceCardMap.get(normalizeToken(examCode)) || null
}

export function requireExamWorkspaceCard(examCode) {
  const workspaceCard = getExamWorkspaceCard(examCode)
  if (!workspaceCard) {
    throw new Error(`Unknown workspace card examCode: ${normalizeToken(examCode) || '<empty>'}`)
  }
  return workspaceCard
}
