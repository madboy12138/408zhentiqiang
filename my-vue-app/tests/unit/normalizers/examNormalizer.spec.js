import {
  normalizeExamAnswer,
  normalizeExamResult,
  normalizeExamReviewPayload,
  normalizeExamSession,
  normalizeExamYearlyStats
} from '../../../src/normalizers/examNormalizer'

describe('examNormalizer', () => {
  it('normalizes exam session and answer payloads from backend fields', () => {
    expect(
      normalizeExamSession({
        id: 5,
        year: 2025,
        duration_minutes: 180,
        objective_score: 28,
        objective_total_score: 40,
        subjective_answered_count: 2,
        subjective_total_count: 4
      })
    ).toMatchObject({
      id: 5,
      year: 2025,
      durationMinutes: 180,
      objectiveScore: 28,
      objectiveTotalScore: 40,
      subjectiveAnsweredCount: 2,
      subjectiveTotalCount: 4
    })

    expect(
      normalizeExamAnswer({
        question_uid: 'exam-q-1',
        selected_option: 'C',
        subjective_answer: '思路',
        is_marked: true,
        is_correct: false
      })
    ).toMatchObject({
      questionUid: 'exam-q-1',
      selectedOption: 'C',
      subjectiveAnswer: '思路',
      isMarked: true,
      isCorrect: false
    })
  })

  it('normalizes exam result and review payloads into review-friendly structures', () => {
    const result = normalizeExamResult({
      session: { id: 9, year: 2024 },
      summary: {
        objective_accuracy: 75,
        subjective_pending_count: 2,
        reviewable_count: 3
      },
      subjects: [{ subject: 'ds', label: '数据结构', correct: 3, submitted: 4, total: 5 }],
      objectiveItems: [
        {
          question_id: 1,
          question_uid: 'obj-1',
          selected_option: 'A',
          correct_answer: 'B'
        }
      ],
      subjectiveItems: [
        {
          question_id: 2,
          question_uid: 'sub-2',
          type: 'subjective',
          subjective_answer: '作答',
          reference_answer: '参考'
        }
      ]
    })

    expect(result.summary).toEqual({
      objectiveAccuracy: 75,
      subjectivePendingCount: 2,
      subjectiveQueuedCount: 0,
      subjectiveProcessingCount: 0,
      subjectiveFailedCount: 0,
      subjectiveGradedCount: 0,
      reviewableCount: 3
    })
    expect(result.objectiveItems[0]).toMatchObject({
      questionId: 1,
      questionUid: 'obj-1',
      selectedOption: 'A',
      correctAnswer: 'B'
    })
    expect(result.subjectiveItems[0]).toMatchObject({
      questionId: 2,
      type: 'subjective',
      subjectiveAnswer: '作答',
      referenceAnswer: '参考'
    })

    const review = normalizeExamReviewPayload({
      summary: { total_review_items: 2 },
      items: [{ question_id: 3, question_uid: 'review-3', selected_option: 'D' }]
    })
    expect(review.summary.totalReviewItems).toBe(2)
    expect(review.items[0]).toMatchObject({
      questionId: 3,
      questionUid: 'review-3',
      selectedOption: 'D'
    })
  })

  it('normalizes yearly stats payloads', () => {
    const payload = normalizeExamYearlyStats({
      overall: {
        ended_session_count: 6,
        average_objective_score: 22,
        best_year: 2024
      },
      years: [{ year: 2024, attempt_count: 2, latest_status: 'submitted' }],
      trend: [{ session_id: 1, year: 2024, objective_accuracy: 80 }]
    })

    expect(payload.overall).toMatchObject({
      endedSessionCount: 6,
      averageObjectiveScore: 22,
      bestYear: 2024
    })
    expect(payload.years[0]).toMatchObject({
      year: 2024,
      attemptCount: 2,
      latestStatus: 'submitted'
    })
    expect(payload.trend[0]).toMatchObject({
      sessionId: 1,
      year: 2024,
      objectiveAccuracy: 80
    })
  })
})
