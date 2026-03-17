const QUESTION_BANK_UPDATE_STORAGE_KEY = 'question-bank.update.v1'
const QUESTION_BANK_UPDATE_EVENT = 'question-bank-updated'

function normalizeAffectedYears(input) {
  const years = Array.isArray(input) ? input : [input]
  return [...new Set(years.map((item) => Number(item)).filter((item) => Number.isFinite(item) && item > 0))]
}

function normalizePayload(payload = {}) {
  return {
    affectedYears: normalizeAffectedYears(payload.affectedYears),
    questionUid: String(payload.questionUid || '').trim(),
    reason: String(payload.reason || 'update').trim() || 'update',
    timestamp: Number(payload.timestamp) || Date.now()
  }
}

export function emitQuestionBankUpdate(payload = {}) {
  const detail = normalizePayload(payload)

  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent(QUESTION_BANK_UPDATE_EVENT, { detail }))
  }

  try {
    localStorage.setItem(QUESTION_BANK_UPDATE_STORAGE_KEY, JSON.stringify(detail))
  } catch {
    // Ignore storage write failures so saves still succeed.
  }

  return detail
}

export function subscribeQuestionBankUpdates(callback) {
  if (typeof window === 'undefined' || typeof callback !== 'function') {
    return () => {}
  }

  const handleCustomEvent = (event) => {
    callback(normalizePayload(event?.detail || {}))
  }

  const handleStorageEvent = (event) => {
    if (event.key !== QUESTION_BANK_UPDATE_STORAGE_KEY || !event.newValue) return
    try {
      callback(normalizePayload(JSON.parse(event.newValue)))
    } catch {
      // Ignore malformed payloads.
    }
  }

  window.addEventListener(QUESTION_BANK_UPDATE_EVENT, handleCustomEvent)
  window.addEventListener('storage', handleStorageEvent)

  return () => {
    window.removeEventListener(QUESTION_BANK_UPDATE_EVENT, handleCustomEvent)
    window.removeEventListener('storage', handleStorageEvent)
  }
}
