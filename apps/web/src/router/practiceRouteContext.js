import { learningSubjectConfig } from '../constants/subjectConfig'

export const PRACTICE_DEFAULT_SUBJECT = String(learningSubjectConfig[0]?.key || 'ds').trim() || 'ds'
export const PRACTICE_ALL_CHAPTER = 'all'
export const PRACTICE_ALL_POINT = 'all'
export const PRACTICE_DEFAULT_MODE = 'guide'

const allowedSubjects = new Set(
  learningSubjectConfig.map((subject) => String(subject?.key || '').trim()).filter(Boolean)
)
const allowedModes = new Set([PRACTICE_DEFAULT_MODE, 'practice'])

function normalizePracticeToken(input, fallback) {
  const normalized = String(Array.isArray(input) ? input[0] : input || '').trim()
  return normalized || fallback
}

export function normalizePracticeSubject(input) {
  const normalized = normalizePracticeToken(input, PRACTICE_DEFAULT_SUBJECT)
  return allowedSubjects.has(normalized) ? normalized : PRACTICE_DEFAULT_SUBJECT
}

export function normalizePracticeMode(input) {
  const normalized = normalizePracticeToken(input, PRACTICE_DEFAULT_MODE)
  return allowedModes.has(normalized) ? normalized : PRACTICE_DEFAULT_MODE
}

export function readPracticeRouteSelection(input = {}) {
  const subject = normalizePracticeSubject(input?.subject)
  const chapter = normalizePracticeToken(input?.chapter, PRACTICE_ALL_CHAPTER)
  const mode = normalizePracticeMode(input?.mode)
  const point = chapter === PRACTICE_ALL_CHAPTER
    ? PRACTICE_ALL_POINT
    : normalizePracticeToken(input?.point, PRACTICE_ALL_POINT)

  return {
    subject,
    chapter,
    point,
    mode
  }
}

export function normalizePracticeRouteSelection(input = {}, tree = null) {
  const selection = readPracticeRouteSelection(input)
  if (!tree) return selection

  const matchedChapter = (Array.isArray(tree?.chapters) ? tree.chapters : []).find(
    (chapter) => String(chapter?.id || '') === selection.chapter
  )

  if (!matchedChapter) {
    return {
      ...selection,
      chapter: PRACTICE_ALL_CHAPTER,
      point: PRACTICE_ALL_POINT
    }
  }

  const pointIds = new Set(
    (Array.isArray(matchedChapter?.points) ? matchedChapter.points : [])
      .map((point) => String(point?.id || '').trim())
      .filter(Boolean)
  )

  return {
    ...selection,
    point: pointIds.has(selection.point) ? selection.point : PRACTICE_ALL_POINT
  }
}

export function isSamePracticeSelection(left = {}, right = {}) {
  const normalizedLeft = readPracticeRouteSelection(left)
  const normalizedRight = readPracticeRouteSelection(right)

  return (
    normalizedLeft.subject === normalizedRight.subject &&
    normalizedLeft.chapter === normalizedRight.chapter &&
    normalizedLeft.point === normalizedRight.point &&
    normalizedLeft.mode === normalizedRight.mode
  )
}

export function buildPracticeQuery(input = {}, tree = null) {
  const selection = tree
    ? normalizePracticeRouteSelection(input, tree)
    : readPracticeRouteSelection(input)

  const query = {}
  if (selection.subject !== PRACTICE_DEFAULT_SUBJECT) {
    query.subject = selection.subject
  }
  if (selection.chapter !== PRACTICE_ALL_CHAPTER) {
    query.chapter = selection.chapter
  }
  if (selection.point !== PRACTICE_ALL_POINT) {
    query.point = selection.point
  }
  if (selection.mode !== PRACTICE_DEFAULT_MODE) {
    query.mode = selection.mode
  }

  return query
}

export function buildPracticeLocation(input = {}, tree = null) {
  return {
    path: '/practice',
    query: buildPracticeQuery(input, tree)
  }
}

export function isPracticeRoute(route) {
  return route?.name === 'practice' || String(route?.path || '').startsWith('/practice')
}

export function isSamePracticeTarget(route, target) {
  if (typeof target === 'string') {
    return String(route?.path || '') === target
  }

  const targetPath = String(target?.path || '')
  if (targetPath !== '/practice') return false
  if (String(route?.path || '') !== targetPath) return false

  return isSamePracticeSelection(route?.query, target?.query)
}
