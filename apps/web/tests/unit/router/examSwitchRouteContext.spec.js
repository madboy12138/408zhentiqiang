import { describe, expect, it } from 'vitest'
import {
  isStrongExamContextRoute,
  resolveExamSwitchNavigationLocation,
  resolveExamSwitchSelectionTarget,
  shouldShowExamSwitchEntry
} from '../../../src/router/examSwitchRouteContext'

describe('resolveExamSwitchSelectionTarget', () => {
  it('sends wrong-book pages back to the wrong-book workspace entry', () => {
    expect(
      resolveExamSwitchSelectionTarget(
        {
          name: 'wrong-book',
          query: {
            exam: '408',
            section: 'ds'
          }
        }
      )
    ).toEqual({
      path: '/wrong-book',
      query: {
        exam: '408',
        section: 'ds'
      }
    })
  })

  it('sends wrong-book review pages to the wrong-book workspace entry', () => {
    expect(
      resolveExamSwitchSelectionTarget(
        {
          name: 'wrong-book-review',
          query: {
            exam: '408',
            section: 'ds',
            questionUid: 'q-1'
          }
        }
      )
    ).toEqual({
      path: '/wrong-book',
      query: {
        exam: '408',
        section: 'ds'
      }
    })
  })

  it('returns mock-exam landing for exam session routes and preserves year', () => {
    expect(
      resolveExamSwitchSelectionTarget(
        {
          name: 'mock-exam-session',
          query: {
            exam: '408',
            year: '2024'
          }
        }
      )
    ).toEqual({
      path: '/mock-exam',
      query: {
        exam: '408',
        year: '2024'
      }
    })
  })

  it('keeps practice pages on the practice entry when exam context stays inside 408', () => {
    expect(
      resolveExamSwitchSelectionTarget({
        name: 'practice',
        query: {
          exam: '408',
          section: 'cn',
          chapter: 'cn-chapter-3',
          point: 'CN-3-2',
          mode: 'practice'
        }
      })
    ).toEqual({
      path: '/practice',
      query: {
        exam: '408',
        section: 'cn',
        chapter: 'cn-chapter-3',
        point: 'CN-3-2',
        mode: 'practice'
      }
    })
  })

  it('defaults to mock-exam landing when the current route is outside workspace pages', () => {
    expect(
      resolveExamSwitchSelectionTarget(
        {
          name: 'welcome',
          query: {}
        }
      )
    ).toBe('/mock-exam')
  })

  it('sanitizes redirect targets with the new exam code instead of preserving strong-context paths', () => {
    expect(
      resolveExamSwitchNavigationLocation('/mock-exam/result/12?exam=408&year=2024&scope=all', '396')
    ).toEqual({
      path: '/mock-exam',
      query: {
        exam: '396',
        year: '2024'
      }
    })

    expect(
      resolveExamSwitchNavigationLocation('/wrong-book/review?exam=408&section=logic&questionUid=q-1', '199')
    ).toEqual({
      path: '/wrong-book',
      query: {
        exam: '199',
        section: 'logic'
      }
    })

    expect(
      resolveExamSwitchNavigationLocation('/practice?exam=408&section=cn&chapter=cn-chapter-3&point=CN-3-2&mode=practice', '408')
    ).toEqual({
      path: '/practice',
      query: {
        exam: '408',
        section: 'cn',
        chapter: 'cn-chapter-3',
        point: 'CN-3-2',
        mode: 'practice'
      }
    })

    expect(
      resolveExamSwitchNavigationLocation('/practice?exam=408&section=cn&mode=practice', '396')
    ).toEqual({
      path: '/mock-exam',
      query: {
        exam: '396'
      }
    })
  })

  it('exposes strong-context visibility rules from a single helper', () => {
    expect(
      isStrongExamContextRoute({
        name: 'mock-exam-review',
        path: '/mock-exam/review/12',
        meta: {}
      })
    ).toBe(true)

    expect(
      shouldShowExamSwitchEntry({
        name: 'wrong-book',
        path: '/wrong-book',
        meta: {}
      })
    ).toBe(true)

    expect(
      shouldShowExamSwitchEntry({
        name: 'wrong-book-review',
        path: '/wrong-book/review',
        meta: {}
      })
    ).toBe(false)
  })
})
