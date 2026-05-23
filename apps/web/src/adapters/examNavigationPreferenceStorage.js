const STORAGE_KEY = 'exam.navigation-preferences.v1'
const DEFAULT_RECENT_LIMIT = 8

function resolveStorage() {
  if (typeof window === 'undefined') return null
  return window.localStorage
}

function normalizeExamCode(value) {
  return String(value || '').trim()
}

function normalizeExamCodeList(value) {
  if (!Array.isArray(value)) return []

  const seen = new Set()
  const result = []
  value.forEach((item) => {
    const examCode = normalizeExamCode(item)
    if (!examCode || seen.has(examCode)) return
    seen.add(examCode)
    result.push(examCode)
  })
  return result
}

function buildStorageKey(scopeKey = '') {
  const normalizedScopeKey = String(scopeKey || '').trim()
  return normalizedScopeKey ? `${STORAGE_KEY}:${normalizedScopeKey}` : STORAGE_KEY
}

function normalizeLastVisitedQuestion(value) {
  if (!value || typeof value !== 'object') return null
  const examCode = normalizeExamCode(value.examCode)
  const year = Number(value.year || 0)
  const questionId = Number(value.questionId || 0)
  if (!examCode || !Number.isFinite(year) || year <= 0 || !Number.isFinite(questionId) || questionId <= 0) {
    return null
  }
  const visitedAt = Number(value.visitedAt || 0)
  return {
    examCode,
    year,
    questionId,
    questionUid: String(value.questionUid || '').trim(),
    visitedAt: Number.isFinite(visitedAt) && visitedAt > 0 ? visitedAt : Date.now()
  }
}

function normalizeSnapshot(snapshot) {
  return {
    favoriteExamCodes: normalizeExamCodeList(snapshot?.favoriteExamCodes),
    recentExamCodes: normalizeExamCodeList(snapshot?.recentExamCodes),
    lastVisitedQuestion: normalizeLastVisitedQuestion(snapshot?.lastVisitedQuestion)
  }
}

function readSnapshotMap(scopeKey = '') {
  const storage = resolveStorage()
  if (!storage) return normalizeSnapshot({})

  try {
    const raw = storage.getItem(buildStorageKey(scopeKey))
    if (!raw) return normalizeSnapshot({})

    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return normalizeSnapshot({})

    return normalizeSnapshot(parsed)
  } catch {
    return normalizeSnapshot({})
  }
}

function writeSnapshotMap(scopeKey = '', snapshot = {}) {
  const storage = resolveStorage()
  if (!storage) return normalizeSnapshot({})

  const normalized = normalizeSnapshot(snapshot)
  try {
    if (!normalized.favoriteExamCodes.length && !normalized.recentExamCodes.length && !normalized.lastVisitedQuestion) {
      storage.removeItem(buildStorageKey(scopeKey))
      return normalized
    }

    storage.setItem(buildStorageKey(scopeKey), JSON.stringify(normalized))
    return normalized
  } catch {
    return normalized
  }
}

export function readExamNavigationPreferences(scopeKey = '') {
  return readSnapshotMap(scopeKey)
}

export function writeExamNavigationPreferences(scopeKey = '', snapshot = {}) {
  return writeSnapshotMap(scopeKey, snapshot)
}

export function clearExamNavigationPreferences(scopeKey = '') {
  const storage = resolveStorage()
  if (!storage) return

  try {
    storage.removeItem(buildStorageKey(scopeKey))
  } catch {
    // Ignore storage failures so navigation stays usable.
  }
}

export function toggleFavoriteExam(scopeKey = '', examCode = '') {
  const normalizedExamCode = normalizeExamCode(examCode)
  if (!normalizedExamCode) return readSnapshotMap(scopeKey)

  const snapshot = readSnapshotMap(scopeKey)
  const favoriteSet = new Set(snapshot.favoriteExamCodes)
  if (favoriteSet.has(normalizedExamCode)) {
    favoriteSet.delete(normalizedExamCode)
  } else {
    favoriteSet.add(normalizedExamCode)
  }

  return writeSnapshotMap(scopeKey, {
    ...snapshot,
    favoriteExamCodes: [...favoriteSet]
  })
}

export function recordRecentExam(scopeKey = '', examCode = '', options = {}) {
  const normalizedExamCode = normalizeExamCode(examCode)
  if (!normalizedExamCode) return readSnapshotMap(scopeKey)

  const limit = Math.max(Number(options?.limit || DEFAULT_RECENT_LIMIT) || DEFAULT_RECENT_LIMIT, 1)
  const snapshot = readSnapshotMap(scopeKey)
  const recentExamCodes = [
    normalizedExamCode,
    ...snapshot.recentExamCodes.filter((item) => item !== normalizedExamCode)
  ].slice(0, limit)

  return writeSnapshotMap(scopeKey, {
    ...snapshot,
    recentExamCodes
  })
}

export function recordLastVisitedQuestion(scopeKey = '', question = {}) {
  const normalizedQuestion = normalizeLastVisitedQuestion({
    ...question,
    visitedAt: Date.now()
  })
  if (!normalizedQuestion) return readSnapshotMap(scopeKey)

  const snapshot = readSnapshotMap(scopeKey)
  return writeSnapshotMap(scopeKey, {
    ...snapshot,
    lastVisitedQuestion: normalizedQuestion
  })
}

