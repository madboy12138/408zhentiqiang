export function normalizeMockExamYear(value) {
  const numeric = Number(Array.isArray(value) ? value[0] : value || 0)
  return Number.isFinite(numeric) && numeric > 0 ? numeric : 0
}

export function resolveMockExamContextYear({ sessionYear = 0, routeYear = 0 } = {}) {
  const normalizedSessionYear = normalizeMockExamYear(sessionYear)
  if (normalizedSessionYear > 0) return normalizedSessionYear
  return normalizeMockExamYear(routeYear)
}

export function buildMockExamYearQuery(year, extraQuery = {}) {
  const query = { ...extraQuery }
  const normalizedYear = normalizeMockExamYear(year)

  delete query.year
  if (normalizedYear > 0) {
    query.year = String(normalizedYear)
  }

  return query
}

export function buildMockExamLandingLocation(year, extraQuery = {}) {
  return {
    path: '/mock-exam',
    query: buildMockExamYearQuery(year, extraQuery)
  }
}

export function buildMockExamSessionLocation(sessionId, year) {
  return {
    path: `/mock-exam/session/${Number(sessionId || 0)}`,
    query: buildMockExamYearQuery(year)
  }
}

export function buildMockExamResultLocation(sessionId, year) {
  return {
    path: `/mock-exam/result/${Number(sessionId || 0)}`,
    query: buildMockExamYearQuery(year)
  }
}

export function buildMockExamReviewLocation(sessionId, options = {}) {
  const {
    scope = 'reviewable',
    from = 'landing',
    year = 0,
    questionUid = ''
  } = options

  const reviewQuery = {
    scope,
    from
  }
  const normalizedQuestionUid = String(questionUid || '').trim()
  if (normalizedQuestionUid) {
    reviewQuery.questionUid = normalizedQuestionUid
  }

  return {
    path: `/mock-exam/review/${Number(sessionId || 0)}`,
    query: buildMockExamYearQuery(year, reviewQuery)
  }
}

export function isMockExamRoute(route) {
  return (
    String(route?.name || '').startsWith('mock-exam') ||
    String(route?.path || '').startsWith('/mock-exam')
  )
}

export function isSameRouteTarget(route, target) {
  if (typeof target === 'string') {
    return String(route?.path || '') === target
  }

  const targetPath = String(target?.path || '')
  if (!targetPath) return false
  if (String(route?.path || '') !== targetPath) return false

  const targetYear = normalizeMockExamYear(target?.query?.year)
  const routeYear = normalizeMockExamYear(route?.query?.year)
  return targetYear === routeYear
}
