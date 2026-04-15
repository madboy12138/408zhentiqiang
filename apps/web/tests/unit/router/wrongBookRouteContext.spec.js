import { describe, expect, it } from 'vitest'
import {
  buildWrongBookLocation,
  buildWrongBookReviewLocation,
  normalizeWrongBookSubject
} from '../../../src/router/wrongBookRouteContext'

describe('wrongBookRouteContext', () => {
  it('normalizes section with explicit exam config only', () => {
    expect(normalizeWrongBookSubject('math', '396')).toBe('math')
    expect(normalizeWrongBookSubject('ds', '396')).toBe('all')
    expect(normalizeWrongBookSubject('ds', '')).toBe('all')
    expect(normalizeWrongBookSubject('all', '')).toBe('all')
  })

  it('builds wrong-book locations without borrowing a default exam', () => {
    expect(buildWrongBookLocation('ds', '')).toEqual({
      path: '/wrong-book',
      query: {}
    })
    expect(buildWrongBookLocation('logic', '396')).toEqual({
      path: '/wrong-book',
      query: {
        exam: '396',
        section: 'logic'
      }
    })
  })

  it('ignores legacy subject route options', () => {
    expect(
      buildWrongBookLocation({
        examCode: '396',
        subject: 'logic'
      })
    ).toEqual({
      path: '/wrong-book',
      query: {
        exam: '396'
      }
    })
  })

  it('keeps review routes scoped by the explicit exam only', () => {
    expect(
      buildWrongBookReviewLocation({
        examCode: '',
        section: 'ds',
        questionUid: 'q1'
      })
    ).toEqual({
      path: '/wrong-book/review',
      query: {
        questionUid: 'q1'
      }
    })
    expect(
      buildWrongBookReviewLocation({
        examCode: '396',
        section: 'writing',
        questionUid: 'q2'
      })
    ).toEqual({
      path: '/wrong-book/review',
      query: {
        exam: '396',
        section: 'writing',
        questionUid: 'q2'
      }
    })
  })
})
