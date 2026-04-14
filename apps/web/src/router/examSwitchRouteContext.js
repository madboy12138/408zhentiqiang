import { buildMockExamLandingLocation, isMockExamRoute, normalizeMockExamYear } from './mockExamRouteContext'
import { isWrongBookRoute } from './wrongBookRouteContext'

export function resolveExamSwitchSelectionTarget(route) {
  if (isWrongBookRoute(route)) {
    return '/wrong-book'
  }

  if (isMockExamRoute(route)) {
    return buildMockExamLandingLocation(normalizeMockExamYear(route?.query?.year))
  }

  return '/mock-exam'
}
