import { describe, expect, it } from 'vitest'

import { normalizeExamAnswer, normalizeExamReviewPayload, normalizeExamSession, normalizeExamYearlyStats } from '../../../src/normalizers/examNormalizer'
import { normalizeOverviewStats } from '../../../src/normalizers/overviewStatsNormalizer'
import { normalizeQuestion } from '../../../src/normalizers/questionNormalizer'

describe('normalizeQuestion', () => {
  it('reads camelCase question payloads', () => {
    const result = normalizeQuestion({
      questionUid: 'q-normalizer-1',
      questionId: 8,
      year: 2025,
      examCode: '408',
      section: 'ds',
      pointIds: ['408-DS-1-1'],
      options: [{ key: 'B', text: '当前选项', label: '旧选项', content: '旧内容' }],
      correctAnswer: 'B',
      referenceAnswer: '参考答案',
      subQuestions: [{ id: 1, stem: '子问' }],
      orderNo: 3
    })

    expect(result.questionUid).toBe('q-normalizer-1')
    expect(result.id).toBe(8)
    expect(result.questionNo).toBe(8)
    expect(result.section).toBe('ds')
    expect(result.sectionLabel).toBe('数据结构')
    expect(result.subjectLabel).toBe('数据结构')
    expect(result.pointIds).toEqual(['408-DS-1-1'])
    expect(result.options).toEqual([{ key: 'B', text: '当前选项' }])
    expect(result.correctAnswer).toBe('B')
    expect(result.referenceAnswer).toBe('参考答案')
    expect(result.subQuestions).toEqual([{ id: 1, stem: '子问' }])
    expect(result.orderNo).toBe(3)
  })

  it('no longer accepts snake_case response keys', () => {
    const result = normalizeQuestion({
      exam_code: '408',
      question_uid: 'legacy-question',
      question_id: 12,
      section: 'ds',
      point_ids: ['LEGACY'],
      options: [{ label: 'A', content: '旧选项' }],
      correct_answer: 'A',
      reference_answer: '旧答案',
      sub_questions: [{ id: 1, stem: '旧子问' }],
      order_no: 9
    })

    expect(result.questionUid).toBe('')
    expect(result.questionNo).toBe(0)
    expect(result.id).toBe(0)
    expect(result.examCode).toBe('')
    expect(result.section).toBe('ds')
    expect(result.sectionLabel).toBe('')
    expect(result.pointIds).toEqual([])
    expect(result.options).toEqual([{ key: '', text: '' }])
    expect(result.correctAnswer).toBe('')
    expect(result.referenceAnswer).toBe('')
    expect(result.subQuestions).toEqual([])
    expect(result.orderNo).toBe(0)
  })
})

describe('normalizeExamSession', () => {
  it('reads camelCase exam payloads', () => {
    const result = normalizeExamSession({
      id: 1,
      durationMinutes: 180,
      standardDurationMinutes: 180,
      roundNo: 3,
      durationSource: 'dynamic_v2',
      durationVersion: 'v2',
      durationSnapshot: { reasonSummary: '你已完成 2 轮训练，上一轮表现稳定，本轮按第 3 轮节奏训练。' },
      startedAt: '2026-04-02T00:00:00Z',
      hasReviewed: true,
      objectiveScore: 42,
      subjectivePendingCount: 1,
      finalTotalScore: 60,
      finalTotalPossible: 100,
      finalScoreReady: true
    })

    expect(result.durationMinutes).toBe(180)
    expect(result.standardDurationMinutes).toBe(180)
    expect(result.roundNo).toBe(3)
    expect(result.durationSource).toBe('dynamic_v2')
    expect(result.durationVersion).toBe('v2')
    expect(result.durationSnapshot).toEqual({ reasonSummary: '你已完成 2 轮训练，上一轮表现稳定，本轮按第 3 轮节奏训练。' })
    expect(result.startedAt).toBe('2026-04-02T00:00:00Z')
    expect(result.hasReviewed).toBe(true)
    expect(result.objectiveScore).toBe(42)
    expect(result.subjectivePendingCount).toBe(1)
    expect(result.finalTotalScore).toBe(60)
    expect(result.finalTotalPossible).toBe(100)
    expect(result.finalScoreReady).toBe(true)
  })

  it('no longer accepts snake_case session keys', () => {
    const result = normalizeExamSession({
      duration_minutes: 180,
      started_at: '2026-04-02T00:00:00Z',
      has_reviewed: true,
      objective_score: 42,
      subjective_pending_count: 1,
      final_total_score: 60,
      final_total_possible: 100,
      final_score_ready: true
    })

    expect(result.durationMinutes).toBe(0)
    expect(result.startedAt).toBe('')
    expect(result.hasReviewed).toBe(false)
    expect(result.objectiveScore).toBe(0)
    expect(result.subjectivePendingCount).toBe(0)
    expect(result.finalTotalScore).toBeNull()
    expect(result.finalTotalPossible).toBeNull()
    expect(result.finalScoreReady).toBe(false)
  })
})

describe('normalizeExamYearlyStats', () => {
  it('no longer accepts snake_case nested stats keys', () => {
    const result = normalizeExamYearlyStats({
      overall: {
        ended_session_count: 3,
        average_objective_score: 55
      },
      years: [
        {
          year: 2025,
          durationRecommendation: {
            standardDurationMinutes: 180,
            recommendedDurationMinutes: 153,
            durationVersion: 'v2',
            reasonSummary: '你已完成 2 轮训练，上一轮表现稳定，本轮按第 3 轮节奏训练。',
            protectionTriggered: false,
            snapshot: { roundNo: 3, performanceLevel: 'neutral' }
          }
        }
      ],
      trend: [
        {
          session_id: 7,
          objective_score: 55
        }
      ]
    })

    expect(result.overall.endedSessionCount).toBe(0)
    expect(result.overall.averageObjectiveScore).toBe(0)
    expect(result.years[0].durationRecommendation).toMatchObject({
      recommendedDurationMinutes: 153,
      snapshot: { roundNo: 3 }
    })
    expect(result.trend[0].sessionId).toBe(0)
    expect(result.trend[0].objectiveScore).toBe(0)
  })
})

describe('normalizeExamReviewPayload', () => {
  it('no longer accepts snake_case review summary keys', () => {
    const result = normalizeExamReviewPayload({
      summary: {
        total_review_items: 5
      }
    })

    expect(result.summary.totalReviewItems).toBe(0)
  })

  it('reads subjective answer attachments from camelCase payloads', () => {
    const answer = normalizeExamAnswer({
      questionUid: 'q-subjective',
      subjectiveAnswerAttachment: {
        url: 'http://test/image.png',
        filename: 'image.png',
        contentType: 'image/png',
        size: 1024,
        uploadedAt: '2026-04-02T00:00:00Z'
      }
    })

    expect(answer.subjectiveAnswerAttachment).toEqual({
      url: 'http://test/image.png',
      filename: 'image.png',
      contentType: 'image/png',
      size: 1024,
      uploadedAt: '2026-04-02T00:00:00Z'
    })
  })

  it('does not map subjective-prefixed review grading fields', () => {
    const result = normalizeExamReviewPayload({
      items: [
        {
          questionUid: 'legacy-grading',
          questionId: 41,
          type: 'subjective',
          subjectiveAnswer: '作答',
          subjectiveGradingStatus: 'graded',
          subjectiveGradingSummary: '旧字段判分完成',
          subjectiveGradingResult: { totalScore: 8 },
          subjectiveGradedAt: '2026-04-02T00:00:00Z',
          subjectiveGradingError: '旧字段错误'
        }
      ]
    })

    expect(result.items[0]).toMatchObject({
      gradingStatus: 'not_applicable',
      gradingSummary: '',
      gradingResult: {},
      gradedAt: '',
      gradingError: ''
    })
  })
})

describe('normalizeOverviewStats', () => {
  it('reads camelCase overview payloads and ignores snake_case fallbacks', () => {
    const camelCaseResult = normalizeOverviewStats({
      overview: {
        totalQuestions: 10,
        submittedQuestions: 5,
        coverageRate: 50,
        objectiveAccuracy: 80
      }
    })
    expect(camelCaseResult.overview.totalQuestions).toBe(10)
    expect(camelCaseResult.overview.submittedQuestions).toBe(5)
    expect(camelCaseResult.overview.coverageRate).toBe(50)
    expect(camelCaseResult.overview.objectiveAccuracy).toBe(80)
    expect(camelCaseResult.sections).toEqual([])

    const legacyResult = normalizeOverviewStats({
      overview: {
        total_questions: 10,
        submitted_questions: 5,
        coverage_rate: 50,
        objective_accuracy: 80
      },
      subjects: [
        {
          subject: 'ds',
          label: '数据结构'
        }
      ]
    })
    expect(legacyResult.overview.totalQuestions).toBe(0)
    expect(legacyResult.overview.submittedQuestions).toBe(0)
    expect(legacyResult.overview.coverageRate).toBe(0)
    expect(legacyResult.overview.objectiveAccuracy).toBe(0)
    expect(legacyResult.sections).toEqual([])
  })
})
