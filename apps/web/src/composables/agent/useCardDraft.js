import { computed, toValue } from 'vue'

const CARD_DRAFT_PREFIX = 'agent:card-draft:'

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

export function useCardDraft(options = {}) {
  const storage = options.storage || getStorage()
  const draftKey = computed(() => buildCardDraftKey(toValue(options.cardType), toValue(options.cardId)))

  function readDraft() {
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
  }

  return {
    draftKey,
    clearDraft,
    readDraft,
    writeDraft
  }
}
