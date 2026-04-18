import { buildMockExamLandingLocation, isMockExamRoute, normalizeMockExamYear } from './mockExamRouteContext'
import { normalizeExamCode, serializeRouteTarget } from './examRouteContext'
import {
  buildPracticeLocation,
  isPracticeRoute,
  isSpecialPracticeExamEnabled,
  readPracticeRouteSelection
} from './practiceRouteContext'
import { buildWrongBookLocation, isWrongBookRoute, normalizeWrongBookSubject } from './wrongBookRouteContext'

const STRONG_EXAM_ROUTE_NAMES = new Set([
  'mock-exam-session',
  'mock-exam-result',
  'mock-exam-review',
  'wrong-book-review'
])

function normalizePath(path) {
  return String(path || '').trim()
}

function isStrongPath(path) {
  const normalizedPath = normalizePath(path)
  return (
    normalizedPath.startsWith('/mock-exam/session/') ||
    normalizedPath.startsWith('/mock-exam/result/') ||
    normalizedPath.startsWith('/mock-exam/review/') ||
    normalizedPath === '/wrong-book/review'
  )
}

function parseTargetRoute(target) {
  if (target && typeof target === 'object') {
    return {
      name: target.name,
      path: normalizePath(target.path || target.fullPath),
      query: target.query || {},
      meta: target.meta || {}
    }
  }

  const serializedTarget = serializeRouteTarget(target)
  if (!serializedTarget) {
    return {
      path: '',
      query: {},
      meta: {}
    }
  }

  const [path, search = ''] = serializedTarget.split('?')
  return {
    path,
    query: Object.fromEntries(new URLSearchParams(search).entries()),
    meta: {}
  }
}

function resolveExamContextStrength(route) {
  const metaStrength = String(route?.meta?.examContext || '').trim()
  if (metaStrength === 'strong' || metaStrength === 'weak') {
    return metaStrength
  }

  const routeName = String(route?.name || '').trim()
  if (STRONG_EXAM_ROUTE_NAMES.has(routeName) || isStrongPath(route?.path)) {
    return 'strong'
  }

  if (isMockExamRoute(route) || isWrongBookRoute(route)) {
    return 'weak'
  }

  return 'none'
}

function resolveWrongBookSelectionTarget(route) {
  const examCode = normalizeExamCode(route?.query?.exam)
  const section = normalizeWrongBookSubject(route?.query?.section, examCode)
  return buildWrongBookLocation({
    examCode,
    section
  })
}

function resolveMockExamSelectionTarget(route) {
  return buildMockExamLandingLocation(normalizeMockExamYear(route?.query?.year), normalizeExamCode(route?.query?.exam))
}

function resolvePracticeSelectionTarget(route) {
  return buildPracticeLocation(readPracticeRouteSelection(route?.query))
}

export function isStrongExamContextRoute(route) {
  return resolveExamContextStrength(parseTargetRoute(route)) === 'strong'
}

export function isWeakExamContextRoute(route) {
  return resolveExamContextStrength(parseTargetRoute(route)) === 'weak'
}

export function shouldShowExamSwitchEntry(route) {
  return isWeakExamContextRoute(route)
}

export function resolveExamSwitchSelectionTarget(route) {
  const normalizedRoute = parseTargetRoute(route)

  if (isPracticeRoute(normalizedRoute) || normalizedRoute.path.startsWith('/practice')) {
    return resolvePracticeSelectionTarget(normalizedRoute)
  }

  if (isWrongBookRoute(normalizedRoute) || normalizedRoute.path.startsWith('/wrong-book')) {
    return resolveWrongBookSelectionTarget(normalizedRoute)
  }

  if (isMockExamRoute(normalizedRoute) || normalizedRoute.path.startsWith('/mock-exam')) {
    return resolveMockExamSelectionTarget(normalizedRoute)
  }

  return '/mock-exam'
}

export function resolveExamSwitchNavigationLocation(routeOrTarget, examCode) {
  const normalizedExamCode = normalizeExamCode(examCode)
  const normalizedRoute = parseTargetRoute(routeOrTarget)

  if (isPracticeRoute(normalizedRoute) || normalizedRoute.path.startsWith('/practice')) {
    if (!isSpecialPracticeExamEnabled(normalizedExamCode)) {
      return buildMockExamLandingLocation(0, normalizedExamCode)
    }

    return buildPracticeLocation({
      ...readPracticeRouteSelection(normalizedRoute?.query),
      examCode: normalizedExamCode
    })
  }

  if (isWrongBookRoute(normalizedRoute) || normalizedRoute.path.startsWith('/wrong-book')) {
    return buildWrongBookLocation({
      examCode: normalizedExamCode,
      section: normalizedRoute?.query?.section
    })
  }

  if (isMockExamRoute(normalizedRoute) || normalizedRoute.path.startsWith('/mock-exam')) {
    return buildMockExamLandingLocation(normalizeMockExamYear(normalizedRoute?.query?.year), normalizedExamCode)
  }

  return buildMockExamLandingLocation(0, normalizedExamCode)
}
