import { describe, expect, it } from 'vitest'
import { resolveExamSwitchSelectionTarget } from '../../../src/router/examSwitchRouteContext'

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
    ).toBe('/wrong-book')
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
    ).toBe('/wrong-book')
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
        year: '2024'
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
})
