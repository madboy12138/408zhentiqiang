import {
  buildMockExamYearTaskState,
  isReviewRecommendedSession,
  isSubjectiveUpdatingSession
} from '../../../src/utils/mockExamLandingTaskStatus'

describe('mockExamLandingTaskStatus', () => {
  it('ignores in-progress sessions when detecting pending task states', () => {
    expect(
      isSubjectiveUpdatingSession({
        status: 'in_progress',
        finalScoreReady: false,
        subjectivePendingCount: 1,
        subjectiveProcessingCount: 0
      })
    ).toBe(false)

    expect(
      isReviewRecommendedSession({
        status: 'in_progress',
        finalScoreReady: true,
        hasReviewed: false
      })
    ).toBe(false)
  })

  it('keeps only the latest review candidate per year', () => {
    const state = buildMockExamYearTaskState([
      {
        id: 11,
        year: 2025,
        status: 'submitted',
        submittedAt: '2026-04-02T12:00:00Z',
        finalScoreReady: true,
        hasReviewed: false
      },
      {
        id: 10,
        year: 2025,
        status: 'submitted',
        submittedAt: '2026-04-01T12:00:00Z',
        finalScoreReady: true,
        hasReviewed: false
      }
    ])

    expect(state.reviewCandidateIdByYear.get(2025)).toBe(11)
  })

  it('keeps only the latest updating candidate per year', () => {
    const state = buildMockExamYearTaskState([
      {
        id: 21,
        year: 2024,
        status: 'submitted',
        submittedAt: '2026-04-02T09:00:00Z',
        finalScoreReady: false,
        subjectivePendingCount: 0,
        subjectiveProcessingCount: 1
      },
      {
        id: 20,
        year: 2024,
        status: 'submitted',
        submittedAt: '2026-04-01T09:00:00Z',
        finalScoreReady: false,
        subjectivePendingCount: 1,
        subjectiveProcessingCount: 0
      }
    ])

    expect(state.updatingCandidateIdByYear.get(2024)).toBe(21)
  })

  it('groups candidates independently by year', () => {
    const state = buildMockExamYearTaskState([
      {
        id: 31,
        year: 2026,
        status: 'submitted',
        submittedAt: '2026-04-02T09:00:00Z',
        finalScoreReady: true,
        hasReviewed: false
      },
      {
        id: 41,
        year: 2025,
        status: 'submitted',
        submittedAt: '2026-04-02T08:00:00Z',
        finalScoreReady: false,
        subjectivePendingCount: 1,
        subjectiveProcessingCount: 0
      }
    ])

    expect(state.reviewCandidateIdByYear.get(2026)).toBe(31)
    expect(state.updatingCandidateIdByYear.get(2025)).toBe(41)
  })
})
