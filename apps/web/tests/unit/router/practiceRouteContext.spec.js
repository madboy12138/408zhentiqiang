import { describe, expect, it } from 'vitest'
import {
  buildPracticeLocation,
  buildPracticeQuery,
  isPracticeRoute,
  isSamePracticeTarget,
  normalizePracticeMode,
  normalizePracticeRouteSelection,
  normalizePracticeSubject,
  readPracticeRouteSelection
} from '../../../src/router/practiceRouteContext.js'

const sampleTree = {
  chapters: [
    {
      id: 'cn-chapter-3',
      points: [
        { id: 'CN-3-1' },
        { id: 'CN-3-2' }
      ]
    }
  ]
}

describe('practiceRouteContext', () => {
  it('normalizes route tokens and keeps /practice as the default state', () => {
    expect(normalizePracticeSubject('cn')).toBe('cn')
    expect(normalizePracticeSubject('oops')).toBe('ds')
    expect(normalizePracticeMode('practice')).toBe('practice')
    expect(normalizePracticeMode('oops')).toBe('guide')

    expect(readPracticeRouteSelection({})).toEqual({
      examCode: '',
      exam: '',
      section: 'ds',
      subject: 'ds',
      chapter: 'all',
      point: 'all',
      mode: 'guide'
    })

    expect(buildPracticeQuery({})).toEqual({})
    expect(buildPracticeLocation({})).toEqual({
      path: '/practice',
      query: {}
    })
  })

  it('builds compact practice locations and clears invalid chapter or point state', () => {
    expect(
      buildPracticeLocation({
        subject: 'cn',
        chapter: 'cn-chapter-3',
        point: 'CN-3-2',
        mode: 'practice'
      }, sampleTree)
    ).toEqual({
      path: '/practice',
      query: {
        section: 'cn',
        chapter: 'cn-chapter-3',
        point: 'CN-3-2',
        mode: 'practice'
      }
    })

    expect(
      normalizePracticeRouteSelection({
        subject: 'cn',
        chapter: 'cn-chapter-3',
        point: 'DS-4-2',
        mode: 'practice'
      }, sampleTree)
    ).toEqual({
      examCode: '',
      exam: '',
      section: 'cn',
      subject: 'cn',
      chapter: 'cn-chapter-3',
      point: 'all',
      mode: 'practice'
    })

    expect(
      normalizePracticeRouteSelection({
        subject: 'cn',
        chapter: 'missing',
        point: 'CN-3-2',
        mode: 'practice'
      }, sampleTree)
    ).toEqual({
      examCode: '',
      exam: '',
      section: 'cn',
      subject: 'cn',
      chapter: 'all',
      point: 'all',
      mode: 'practice'
    })
  })

  it('recognizes practice routes and compares targets by the full practice state', () => {
    expect(isPracticeRoute({ name: 'practice', path: '/practice' })).toBe(true)
    expect(isPracticeRoute({ name: 'mock-exam', path: '/mock-exam' })).toBe(false)

    expect(
      isSamePracticeTarget(
        {
          path: '/practice',
          query: {
            section: 'cn',
            chapter: 'cn-chapter-3',
            point: 'CN-3-2',
            mode: 'practice'
          }
        },
        buildPracticeLocation({
          subject: 'cn',
          chapter: 'cn-chapter-3',
          point: 'CN-3-2',
          mode: 'practice'
        })
      )
    ).toBe(true)

    expect(
      isSamePracticeTarget(
        {
          path: '/practice',
          query: {
            section: 'cn',
            chapter: 'cn-chapter-3',
            point: 'CN-3-1',
            mode: 'practice'
          }
        },
        buildPracticeLocation({
          subject: 'cn',
          chapter: 'cn-chapter-3',
          point: 'CN-3-2',
          mode: 'practice'
        })
      )
    ).toBe(false)
  })
})
