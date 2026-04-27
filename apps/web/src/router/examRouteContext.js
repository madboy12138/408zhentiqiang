import { isValidExamCode } from '@zhentiqiang/frontend-shared/exams'

export const EXAM_QUERY_KEY = 'exam'

function normalizeToken(value) {
  return String(Array.isArray(value) ? value[0] : value || '').trim()
}

export function normalizeExamCode(value) {
  const normalized = normalizeToken(value)
  return isValidExamCode(normalized) ? normalized : ''
}

export function hasValidExamCode(value) {
  return Boolean(normalizeExamCode(value))
}

export function buildExamScopedQuery(examCode, extraQuery = {}) {
  const normalizedExamCode = normalizeExamCode(examCode)
  const query = Object.fromEntries(
    Object.entries(extraQuery || {})
      .map(([key, value]) => [String(key || '').trim(), value])
      .filter(([key, value]) => key && value != null && String(value || '').trim() !== '')
  )

  delete query[EXAM_QUERY_KEY]
  if (normalizedExamCode) {
    query[EXAM_QUERY_KEY] = normalizedExamCode
  }

  return query
}
