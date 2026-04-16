const STORAGE_KEY = 'mock-exam.landing-hero.v1'

function resolveStorage() {
  if (typeof window === 'undefined') return null
  return window.sessionStorage
}

function buildSnapshotKey(account, examCode, year) {
  const normalizedAccount = String(account || '').trim()
  const normalizedExamCode = String(examCode || '').trim()
  const normalizedYear = Number(year || 0)
  if (!normalizedAccount || !normalizedExamCode || !normalizedYear) return ''
  return `${normalizedAccount}:${normalizedExamCode}:${normalizedYear}`
}

function readSnapshotMap() {
  const storage = resolveStorage()
  if (!storage) return {}

  try {
    const raw = storage.getItem(STORAGE_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}
    return parsed
  } catch {
    return {}
  }
}

function writeSnapshotMap(snapshotMap) {
  const storage = resolveStorage()
  if (!storage) return

  try {
    if (!snapshotMap || !Object.keys(snapshotMap).length) {
      storage.removeItem(STORAGE_KEY)
      return
    }
    storage.setItem(STORAGE_KEY, JSON.stringify(snapshotMap))
  } catch {
    // Ignore storage failures to keep landing non-blocking.
  }
}

function normalizeSnapshot(snapshot) {
  const actionMode = String(snapshot?.actionMode || '').trim()
  if (!['resume', 'view_result', 'review'].includes(actionMode)) return null

  return {
    year: Number(snapshot?.year || 0),
    actionMode,
    summaryText: String(snapshot?.summaryText || '').trim(),
    bannerText: String(snapshot?.bannerText || '').trim(),
    sessionId: Number(snapshot?.sessionId || 0),
    updatedAt: String(snapshot?.updatedAt || '').trim()
  }
}

export function readMockExamLandingHeroSnapshot(account, examCode, year) {
  const snapshotKey = buildSnapshotKey(account, examCode, year)
  if (!snapshotKey) return null

  const snapshot = readSnapshotMap()[snapshotKey]
  return normalizeSnapshot(snapshot)
}

export function writeMockExamLandingHeroSnapshot(account, examCode, year, snapshot) {
  const snapshotKey = buildSnapshotKey(account, examCode, year)
  if (!snapshotKey) return

  const normalized = normalizeSnapshot({
    ...snapshot,
    year: Number(year || 0),
    updatedAt: new Date().toISOString()
  })

  if (!normalized) {
    clearMockExamLandingHeroSnapshot(account, examCode, year)
    return
  }

  const snapshotMap = readSnapshotMap()
  snapshotMap[snapshotKey] = normalized
  writeSnapshotMap(snapshotMap)
}

export function clearMockExamLandingHeroSnapshot(account, examCode, year) {
  const snapshotKey = buildSnapshotKey(account, examCode, year)
  if (!snapshotKey) return

  const snapshotMap = readSnapshotMap()
  if (!snapshotMap[snapshotKey]) return
  delete snapshotMap[snapshotKey]
  writeSnapshotMap(snapshotMap)
}
