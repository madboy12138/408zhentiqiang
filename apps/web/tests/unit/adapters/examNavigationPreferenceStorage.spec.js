import {
  clearExamNavigationPreferences,
  readExamNavigationPreferences,
  recordRecentExam,
  toggleFavoriteExam
} from '../../../src/adapters/examNavigationPreferenceStorage'

describe('examNavigationPreferenceStorage', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('keeps favorites and recent exams isolated by scopeKey', () => {
    toggleFavoriteExam('guest', '408')
    recordRecentExam('guest', '396')
    toggleFavoriteExam('tester', '199')

    expect(readExamNavigationPreferences('guest')).toEqual({
      favoriteExamCodes: ['408'],
      recentExamCodes: ['396'],
      lastVisitedQuestion: null
    })
    expect(readExamNavigationPreferences('tester')).toEqual({
      favoriteExamCodes: ['199'],
      recentExamCodes: [],
      lastVisitedQuestion: null
    })
  })

  it('deduplicates recent exams and ignores blank values', () => {
    recordRecentExam('guest', '408')
    recordRecentExam('guest', '396')
    recordRecentExam('guest', '408')
    recordRecentExam('guest', '')

    expect(readExamNavigationPreferences('guest')).toEqual({
      favoriteExamCodes: [],
      recentExamCodes: ['408', '396'],
      lastVisitedQuestion: null
    })
  })

  it('clears a scope without affecting others', () => {
    toggleFavoriteExam('guest', '408')
    toggleFavoriteExam('tester', '396')

    clearExamNavigationPreferences('guest')

    expect(readExamNavigationPreferences('guest')).toEqual({
      favoriteExamCodes: [],
      recentExamCodes: [],
      lastVisitedQuestion: null
    })
    expect(readExamNavigationPreferences('tester')).toEqual({
      favoriteExamCodes: ['396'],
      recentExamCodes: [],
      lastVisitedQuestion: null
    })
  })
})
