import { computed, toValue } from 'vue'

const CARD_DRAFT_PREFIX = 'agent:card-draft:'
const LEGACY_DIAGNOSTIC_DRAFT_PREFIX = 'agent:diagnostic:draft:'

function getStorage() {
  if (typeof localStorage === 'undefined') return null
  return localStorage
}

function normalizeKeyPart(value) {
  return String(value ?? '').trim()
}

export function buildCardDraftKey(cardType, cardId) {
  const type = normalizeKeyPart(cardType)
  const id = normalizeKeyPart(cardId)
  if (!type || !id) return ''
  return `${CARD_DRAFT_PREFIX}${type}:${id}`
}

export function buildLegacyDiagnosticDraftKey(cardId, diagnosticTestId) {
  const id = normalizeKeyPart(cardId)
  const testId = normalizeKeyPart(diagnosticTestId)
  if (!id || !testId) return ''
  return `${LEGACY_DIAGNOSTIC_DRAFT_PREFIX}${id}:${testId}`
}

export function migrateLegacyDraft({ legacyKey, targetKey, storage = getStorage() }) {
  if (!storage || !legacyKey || !targetKey || legacyKey === targetKey) return false
  const existing = storage.getItem(targetKey)
  const legacy = storage.getItem(legacyKey)
  if (legacy !== null && existing === null) {
    storage.setItem(targetKey, legacy)
  }
  if (legacy !== null) {
    storage.removeItem(legacyKey)
    return true
  }
  return false
}

export function useCardDraft(options = {}) {
  const storage = options.storage || getStorage()
  const draftKey = computed(() => buildCardDraftKey(toValue(options.cardType), toValue(options.cardId)))

  function resolveLegacyKeys() {
    const raw = toValue(options.legacyKeys) || []
    return Array.isArray(raw) ? raw.filter(Boolean) : []
  }

  function migrateLegacyDrafts() {
    const key = draftKey.value
    if (!storage || !key) return false
    return resolveLegacyKeys().some((legacyKey) => migrateLegacyDraft({ legacyKey, targetKey: key, storage }))
  }

  function readDraft() {
    migrateLegacyDrafts()
    if (!storage || !draftKey.value) return null
    const raw = storage.getItem(draftKey.value)
    if (!raw) return null
    try {
      return JSON.parse(raw)
    } catch {
      storage.removeItem(draftKey.value)
      return null
    }
  }

  function writeDraft(value) {
    if (!storage || !draftKey.value) return
    storage.setItem(draftKey.value, JSON.stringify(value))
  }

  function clearDraft() {
    if (!storage || !draftKey.value) return
    storage.removeItem(draftKey.value)
    for (const legacyKey of resolveLegacyKeys()) {
      storage.removeItem(legacyKey)
    }
  }

  return {
    draftKey,
    clearDraft,
    migrateLegacyDrafts,
    readDraft,
    writeDraft
  }
}
