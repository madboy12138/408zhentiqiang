import { describe, expect, it } from 'vitest'
import {
  buildPracticeLocation,
  buildPracticeQuery,
  isPracticeRoute,
  isSamePracticeTarget,
  isSpecialPracticeExamEnabled,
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
  it('enables special practice only for configured exams and keeps route defaults compact', () => {
    expect(isSpecialPracticeExamEnabled('408')).toBe(true)
    expect(isSpecialPracticeExamEnabled('396')).toBe(false)

    expect(normalizePracticeSubject('cn', '408')).toBe('cn')
    expect(normalizePracticeSubject('oops', '408')).toBe('ds')
    expect(normalizePracticeSubject('logic', '396')).toBe('')

    expect(readPracticeRouteSelection({ exam: '408' })).toEqual({
      examCode: '408',
      exam: '408',
      section: 'ds',
      subject: 'ds',
      chapter: 'all',
      point: 'all'
    })

    expect(buildPracticeQuery({ examCode: '408' })).toEqual({
      exam: '408'
    })
    expect(buildPracticeLocation({ examCode: '408' })).toEqual({
      path: '/practice',
      query: {
        exam: '408'
      }
    })
  })

  it('builds compact practice locations and clears invalid chapter or point state', () => {
    expect(
      buildPracticeLocation(
        {
          examCode: '408',
          subject: 'cn',
          chapter: 'cn-chapter-3',
          point: 'CN-3-2'
        },
        sampleTree
      )
    ).toEqual({
      path: '/practice',
      query: {
        exam: '408',
        section: 'cn',
        chapter: 'cn-chapter-3',
        point: 'CN-3-2'
      }
    })

    expect(
      normalizePracticeRouteSelection(
        {
          exam: '408',
          subject: 'cn',
          chapter: 'cn-chapter-3',
          point: 'DS-4-2'
        },
        sampleTree
      )
    ).toEqual({
      examCode: '408',
      exam: '408',
      section: 'cn',
      subject: 'cn',
      chapter: 'cn-chapter-3',
      point: 'all'
    })

    expect(
      normalizePracticeRouteSelection(
        {
          exam: '408',
          subject: 'cn',
          chapter: 'missing',
          point: 'CN-3-2'
        },
        sampleTree
      )
    ).toEqual({
      examCode: '408',
      exam: '408',
      section: 'cn',
      subject: 'cn',
      chapter: 'all',
      point: 'all'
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
            exam: '408',
            section: 'cn',
            chapter: 'cn-chapter-3',
            point: 'CN-3-2'
          }
        },
        buildPracticeLocation({
          examCode: '408',
          subject: 'cn',
          chapter: 'cn-chapter-3',
          point: 'CN-3-2'
        })
      )
    ).toBe(true)

    expect(
      isSamePracticeTarget(
        {
          path: '/practice',
          query: {
            exam: '408',
            section: 'cn',
            chapter: 'cn-chapter-3',
            point: 'CN-3-1'
          }
        },
        buildPracticeLocation({
          examCode: '408',
          subject: 'cn',
          chapter: 'cn-chapter-3',
          point: 'CN-3-2'
        })
      )
    ).toBe(false)
  })
})
