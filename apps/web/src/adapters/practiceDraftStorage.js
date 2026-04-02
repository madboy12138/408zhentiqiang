const STORAGE_KEY = 'question.subjective-drafts.v1'

function resolveStorage() {
  if (typeof window === 'undefined') return null
  return window.localStorage
}

export function readPracticeDrafts() {
  const storage = resolveStorage()
  if (!storage) return {}

  try {
    const raw = storage.getItem(STORAGE_KEY)
    if (!raw) return {}

    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}

    return Object.fromEntries(
      Object.entries(parsed)
        .map(([key, value]) => [String(key || '').trim(), String(value || '')])
        .filter(([key, value]) => key && value.length > 0)
    )
  } catch {
    return {}
  }
}

export function writePracticeDrafts(draftMap) {
  const storage = resolveStorage()
  if (!storage) return

  const snapshot = Object.fromEntries(
    Object.entries(draftMap || {})
      .map(([key, value]) => [String(key || '').trim(), String(value || '')])
      .filter(([key, value]) => key && value.length > 0)
  )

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
