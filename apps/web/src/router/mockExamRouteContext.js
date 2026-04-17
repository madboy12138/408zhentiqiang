import { buildExamScopedQuery, normalizeExamCode } from './examRouteContext'

export function normalizeMockExamYear(value) {
  const numeric = Number(Array.isArray(value) ? value[0] : value || 0)
  return Number.isFinite(numeric) && numeric > 0 ? numeric : 0
}

function normalizeQuestionUid(value) {
  return String(Array.isArray(value) ? value[0] : value || '').trim()
}

export function resolveMockExamContextYear({ sessionYear = 0, routeYear = 0 } = {}) {
  const normalizedSessionYear = normalizeMockExamYear(sessionYear)
  if (normalizedSessionYear > 0) return normalizedSessionYear
  return normalizeMockExamYear(routeYear)
}

function resolveMockExamQueryArgs(examCodeOrExtra = '', extraQuery = {}) {
  if (examCodeOrExtra && typeof examCodeOrExtra === 'object' && !Array.isArray(examCodeOrExtra)) {
    return {
      examCode: '',
      extraQuery: examCodeOrExtra
    }
  }

  return {
    examCode: examCodeOrExtra,
    extraQuery
  }
}

export function buildMockExamLandingQuery(year, examCode = '') {
  return buildMockExamYearQuery(year, normalizeExamCode(examCode))
}

export function buildMockExamYearQuery(year, examCodeOrExtra = '', extraQuery = {}) {
  const resolved = resolveMockExamQueryArgs(examCodeOrExtra, extraQuery)
  const query = buildExamScopedQuery(normalizeExamCode(resolved.examCode), resolved.extraQuery)
  const normalizedYear = normalizeMockExamYear(year)

  delete query.year
  if (normalizedYear > 0) {
    query.year = String(normalizedYear)
  }

  return query
}

export function buildMockExamLandingLocation(year, examCode = '') {
  return {
    path: '/mock-exam',
    query: buildMockExamLandingQuery(year, examCode)
  }
}

export function buildMockExamSessionLocation(sessionId, year, examCode = '', questionUid = '') {
  const normalizedQuestionUid = normalizeQuestionUid(questionUid)
  return {
    path: `/mock-exam/session/${Number(sessionId || 0)}`,
    query: buildMockExamYearQuery(year, examCode, normalizedQuestionUid ? { questionUid: normalizedQuestionUid } : {})
  }
}

export function buildMockExamResultLocation(sessionId, year, examCode = '') {
  return {
    path: `/mock-exam/result/${Number(sessionId || 0)}`,
    query: buildMockExamYearQuery(year, examCode)
  }
}

export function buildMockExamReviewLocation(sessionId, options = {}) {
  const {
    scope = 'reviewable',
    from = 'landing',
    year = 0,
    examCode = '',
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
    query: buildMockExamYearQuery(year, examCode, reviewQuery)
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
  const targetExam = normalizeExamCode(target?.query?.exam)
  const routeExam = normalizeExamCode(route?.query?.exam)
  return targetYear === routeYear && targetExam === routeExam
}
