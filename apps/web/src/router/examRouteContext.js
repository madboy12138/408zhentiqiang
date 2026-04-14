import { isValidExamCode, listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'

export const EXAM_QUERY_KEY = 'exam'
export const EXAM_SELECTION_ROUTE_NAME = 'exam-select'
export const EXAM_SELECTION_PATH = '/exam-select'
export const EXAM_SELECTION_REDIRECT_QUERY_KEY = 'redirect'

const defaultExamCode = String(listExamDefinitions()[0]?.code || '').trim()

function normalizeToken(value) {
  return String(Array.isArray(value) ? value[0] : value || '').trim()
}

export function getDefaultExamCode() {
  return defaultExamCode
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

function encodeQuery(query = {}) {
  const params = new URLSearchParams()
  Object.entries(query).forEach(([key, value]) => {
    if (value == null) return
    const normalizedKey = String(key || '').trim()
    if (!normalizedKey) return

    if (Array.isArray(value)) {
      value.forEach((item) => {
        const normalizedValue = String(item || '').trim()
        if (normalizedValue) {
          params.append(normalizedKey, normalizedValue)
        }
      })
      return
    }

    const normalizedValue = String(value || '').trim()
    if (normalizedValue) {
      params.set(normalizedKey, normalizedValue)
    }
  })
  const serialized = params.toString()
  return serialized ? `?${serialized}` : ''
}

export function serializeRouteTarget(target) {
  if (typeof target === 'string') {
    const normalizedTarget = normalizeToken(target)
    return normalizedTarget.startsWith('/') ? normalizedTarget : ''
  }

  const path = normalizeToken(target?.fullPath || target?.path)
  if (!path.startsWith('/')) return ''
  if (target?.fullPath) return path
  return `${path}${encodeQuery(target?.query)}`
}

export function buildExamSelectionLocation(target = '/mock-exam') {
  const redirectTarget = serializeRouteTarget(target) || '/mock-exam'
  return {
    path: EXAM_SELECTION_PATH,
    query: {
      [EXAM_SELECTION_REDIRECT_QUERY_KEY]: redirectTarget
    }
  }
}

export function resolveExamSelectionRedirectTarget(query = {}) {
  const redirectTarget = normalizeToken(query?.[EXAM_SELECTION_REDIRECT_QUERY_KEY])
  return redirectTarget.startsWith('/') ? redirectTarget : '/mock-exam'
}

export function buildRedirectLocationWithExam(redirectTarget, examCode) {
  const normalizedExamCode = normalizeExamCode(examCode)
  const normalizedTarget = normalizeToken(redirectTarget)
  const safeTarget = normalizedTarget.startsWith('/') ? normalizedTarget : '/mock-exam'
  const [path, search = ''] = safeTarget.split('?')
  const params = new URLSearchParams(search)
  if (normalizedExamCode) {
    params.set(EXAM_QUERY_KEY, normalizedExamCode)
  } else {
    params.delete(EXAM_QUERY_KEY)
  }

  return {
    path: path || '/mock-exam',
    query: Object.fromEntries(params.entries())
  }
}

export function isExamSelectionRoute(route) {
  return route?.name === EXAM_SELECTION_ROUTE_NAME || normalizeToken(route?.path) === EXAM_SELECTION_PATH
}
