import {
  normalizeExamAnswer,
  normalizeExamResult,
  normalizeExamReviewPayload,
  normalizeExamSession,
  normalizeExamYearlyStats
} from '../../../src/normalizers/examNormalizer'

describe('examNormalizer', () => {
  it('normalizes camelCase exam session and answer payloads', () => {
    expect(
      normalizeExamSession({
        id: 5,
        year: 2025,
        durationMinutes: 180,
        standardDurationMinutes: 180,
        roundNo: 2,
        durationSource: 'dynamic_v2',
        durationVersion: 'v2',
        durationSnapshot: { reasonSummary: '你已完成 1 轮训练，上一轮表现稳定，本轮按第 2 轮节奏训练。', performanceFactor: 1 },
        objectiveScore: 28,
        objectiveTotalScore: 40,
        subjectiveAnsweredCount: 2,
        subjectiveTotalCount: 4
      })
    ).toMatchObject({
      id: 5,
      year: 2025,
      durationMinutes: 180,
      standardDurationMinutes: 180,
      roundNo: 2,
      durationSource: 'dynamic_v2',
      durationVersion: 'v2',
      durationSnapshot: { reasonSummary: '你已完成 1 轮训练，上一轮表现稳定，本轮按第 2 轮节奏训练。', performanceFactor: 1 },
      objectiveScore: 28,
      objectiveTotalScore: 40,
      subjectiveAnsweredCount: 2,
      subjectiveTotalCount: 4
    })

    expect(
      normalizeExamAnswer({
        questionUid: 'exam-q-1',
        selectedOption: 'C',
        subjectiveAnswer: '思路',
        isMarked: true,
        isCorrect: false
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
        objectiveAccuracy: 75,
        subjectivePendingCount: 2,
        reviewableCount: 3
      },
      sections: [{ section: 'ds', label: '数据结构', correct: 3, submitted: 4, total: 5 }],
      objectiveItems: [
        {
          questionId: 1,
          questionUid: 'obj-1',
          selectedOption: 'A',
          correctAnswer: 'B'
        }
      ],
      subjectiveItems: [
        {
          questionId: 2,
          questionUid: 'sub-2',
          type: 'subjective',
          subjectiveAnswer: '作答',
          referenceAnswer: '参考'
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
    expect(result.sections).toEqual([
      { section: 'ds', label: '数据结构', correct: 3, submitted: 4, total: 5 }
    ])

    const review = normalizeExamReviewPayload({
      summary: { totalReviewItems: 2 },
      items: [{ questionId: 3, questionUid: 'review-3', selectedOption: 'D' }]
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
        endedSessionCount: 6,
        averageObjectiveScore: 22,
        bestYear: 2024
      },
      years: [
        {
          year: 2024,
          attemptCount: 2,
          latestStatus: 'submitted',
          durationRecommendation: {
            standardDurationMinutes: 180,
            recommendedDurationMinutes: 166,
            durationVersion: 'v2',
            reasonSummary: '你已完成 1 轮训练，上一轮表现稳定，本轮按第 2 轮节奏训练。',
            protectionTriggered: false,
            snapshot: { roundNo: 2, performanceFactor: 1, performanceLevel: 'neutral' }
          }
        }
      ],
      trend: [{ sessionId: 1, year: 2024, objectiveAccuracy: 80 }]
    })

    expect(payload.overall).toMatchObject({
      endedSessionCount: 6,
      averageObjectiveScore: 22,
      bestYear: 2024
    })
    expect(payload.years[0]).toMatchObject({
      year: 2024,
      attemptCount: 2,
      latestStatus: 'submitted',
      durationRecommendation: {
        standardDurationMinutes: 180,
        recommendedDurationMinutes: 166,
        durationVersion: 'v2',
        reasonSummary: '你已完成 1 轮训练，上一轮表现稳定，本轮按第 2 轮节奏训练。',
        protectionTriggered: false,
        snapshot: { roundNo: 2, performanceFactor: 1, performanceLevel: 'neutral' }
      }
    })
    expect(payload.trend[0]).toMatchObject({
      sessionId: 1,
      year: 2024,
      objectiveAccuracy: 80
    })
  })

  it('no longer maps legacy snake_case fields', () => {
    expect(
      normalizeExamSession({
        duration_minutes: 180,
        objective_score: 28
      })
    ).toMatchObject({
      durationMinutes: 0,
      objectiveScore: 0
    })

    expect(
      normalizeExamAnswer({
        question_uid: 'exam-q-1',
        selected_option: 'C',
        subjective_answer: '思路'
      })
    ).toMatchObject({
      questionUid: '',
      selectedOption: '',
      subjectiveAnswer: ''
    })

    expect(
      normalizeExamResult({
        subjects: [{ subject: 'ds', label: '数据结构', correct: 3, submitted: 4, total: 5 }]
      }).sections
    ).toEqual([])
  })
})
