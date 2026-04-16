const STORAGE_KEY = 'question.subjective-drafts.v2'

function normalizeExamCode(examCode = '') {
  return String(examCode || '').trim()
}

function resolveStorage() {
  if (typeof window === 'undefined') return null
  return window.localStorage
}

function normalizeDraftMap(rawValue) {
  if (!rawValue || typeof rawValue !== 'object') return {}
  return Object.fromEntries(
    Object.entries(rawValue)
      .map(([key, value]) => [String(key || '').trim(), String(value || '')])
      .filter(([key, value]) => key && value.length > 0)
  )
}

export function readPracticeDraftBuckets() {
  const storage = resolveStorage()
  if (!storage) return {}

  try {
    const raw = storage.getItem(STORAGE_KEY)
    if (!raw) return {}

    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}

    return Object.fromEntries(
      Object.entries(parsed)
        .map(([examCode, draftMap]) => [String(examCode || '').trim(), normalizeDraftMap(draftMap)])
        .filter(([examCode, draftMap]) => examCode && Object.keys(draftMap).length > 0)
    )
  } catch {
    return {}
  }
}

export function readPracticeDrafts(examCode = '') {
  const bucketKey = normalizeExamCode(examCode)
  if (!bucketKey) return {}
  return readPracticeDraftBuckets()[bucketKey] || {}
}

export function writePracticeDrafts(examCode, draftMap) {
  const storage = resolveStorage()
  if (!storage) return

  const normalizedExamCode = normalizeExamCode(examCode)
  if (!normalizedExamCode) return

  const snapshot = readPracticeDraftBuckets()
  const normalizedDraftMap = normalizeDraftMap(draftMap)
  if (Object.keys(normalizedDraftMap).length) {
    snapshot[normalizedExamCode] = normalizedDraftMap
  } else {
    delete snapshot[normalizedExamCode]
  }

  try {
    if (!Object.keys(snapshot).length) {
      storage.removeItem(STORAGE_KEY)
      return
    }

    storage.setItem(STORAGE_KEY, JSON.stringify(snapshot))
  } catch {
    // Ignore storage failures so answering stays non-blocking.
  }
}
