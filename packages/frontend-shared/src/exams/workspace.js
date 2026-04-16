import workspaceCardDocument from '../../../../config/exams/workspace_cards.json'

function normalizeToken(value) {
  return String(value || '').trim()
}

export const WORKSPACE_CARD_ICON_KEYS = Object.freeze(['cpu-core', 'finance-graph', 'book-sprout', 'target-growth'])
export const WORKSPACE_CARD_ACCENT_TONES = Object.freeze(['blue', 'indigo', 'teal', 'orange'])

const supportedIconKeys = new Set(WORKSPACE_CARD_ICON_KEYS)
const supportedAccentTones = new Set(WORKSPACE_CARD_ACCENT_TONES)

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
