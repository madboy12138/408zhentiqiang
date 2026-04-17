import { describe, expect, it } from 'vitest'
import {
  buildMockExamLandingLocation,
  buildMockExamLandingQuery,
  buildMockExamResultLocation,
  buildMockExamReviewLocation,
  buildMockExamSessionLocation,
  buildMockExamYearQuery,
  isMockExamRoute,
  isSameRouteTarget,
  normalizeMockExamYear,
  resolveMockExamContextYear
} from '../../../src/router/mockExamRouteContext.js'

describe('mockExamRouteContext', () => {
  it('normalizes year-like values and resolves session year before route year', () => {
    expect(normalizeMockExamYear('2024')).toBe(2024)
    expect(normalizeMockExamYear(['2025'])).toBe(2025)
    expect(normalizeMockExamYear('')).toBe(0)
    expect(normalizeMockExamYear('oops')).toBe(0)

    expect(
      resolveMockExamContextYear({
        sessionYear: 2026,
        routeYear: '2024'
      })
    ).toBe(2026)

    expect(
      resolveMockExamContextYear({
        sessionYear: 0,
        routeYear: '2024'
      })
    ).toBe(2024)
  })

  it('builds mock-exam route locations with normalized year query', () => {
    expect(buildMockExamYearQuery(2024, { scope: 'all', from: 'result' })).toEqual({
      scope: 'all',
      from: 'result',
      year: '2024'
    })

    expect(buildMockExamLandingQuery(0, '408')).toEqual({
      exam: '408'
    })

    expect(buildMockExamLandingLocation(0, '408')).toEqual({
      path: '/mock-exam',
      query: { exam: '408' }
    })

    expect(buildMockExamSessionLocation(12, 2024)).toEqual({
      path: '/mock-exam/session/12',
      query: { year: '2024' }
    })

    expect(buildMockExamSessionLocation(12, 2024, '408', 'q-session-2')).toEqual({
      path: '/mock-exam/session/12',
      query: {
        questionUid: 'q-session-2',
        exam: '408',
        year: '2024'
      }
    })

    expect(buildMockExamResultLocation(12, 2024)).toEqual({
      path: '/mock-exam/result/12',
      query: { year: '2024' }
    })

    expect(
      buildMockExamReviewLocation(12, {
        scope: 'wrong_only',
        from: 'result',
        year: 2024,
        questionUid: 'q-12'
      })
    ).toEqual({
      path: '/mock-exam/review/12',
      query: {
        scope: 'wrong_only',
        from: 'result',
        questionUid: 'q-12',
        year: '2024'
      }
    })

    expect(
      buildMockExamReviewLocation(12, {
        scope: 'all',
        from: 'result',
        year: 2024
      })
    ).toEqual({
      path: '/mock-exam/review/12',
      query: {
        scope: 'all',
        from: 'result',
        year: '2024'
      }
    })
  })

  it('recognizes mock-exam routes and compares landing targets by path plus year', () => {
    expect(isMockExamRoute({ name: 'mock-exam-result', path: '/mock-exam/result/12' })).toBe(true)
    expect(isMockExamRoute({ name: 'practice', path: '/practice' })).toBe(false)

    expect(
      isSameRouteTarget(
        { path: '/mock-exam', query: { year: '2024' } },
        buildMockExamLandingLocation(2024)
      )
    ).toBe(true)

    expect(
      isSameRouteTarget(
        { path: '/mock-exam', query: { year: '2025' } },
        buildMockExamLandingLocation(2024)
      )
    ).toBe(false)
  })
})
