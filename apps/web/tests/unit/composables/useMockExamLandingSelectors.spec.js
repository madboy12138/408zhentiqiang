import { ref } from 'vue'
import { useMockExamLandingSelectors } from '../../../src/composables/useMockExamLandingSelectors'

describe('useMockExamLandingSelectors', () => {
  it('builds recommendation and visible history slices from shared state', () => {
    const years = ref([2024, 2025, 2023])
    const selectedYear = ref(2025)
    const currentSession = ref({
      id: 7,
      year: 2025,
      usedMinutes: 42
    })
    const historyItems = ref([
      { id: 1, year: 2025, status: 'submitted' },
      { id: 2, year: 2024, status: 'submitted' },
      { id: 3, year: 2023, status: 'submitted' },
      { id: 4, year: 2022, status: 'submitted' },
      { id: 5, year: 2021, status: 'submitted' }
    ])
    const statsPayload = ref({
      overall: {
        endedSessionCount: 3,
        averageObjectiveScore: 24,
        averageObjectiveAccuracy: 60,
        averageDurationMinutes: 120,
        bestObjectiveScore: 30,
        bestObjectiveTotalScore: 40,
        bestYear: 2024,
        latestObjectiveScore: 26,
        latestObjectiveTotalScore: 40,
        latestYear: 2025,
        latestSubmittedAt: '2026-03-01T10:00:00Z',
        latestUsedMinutes: 120,
        recentTrendDelta: 6
      },
      years: [
        {
          year: 2025,
          attemptCount: 1,
          averageObjectiveScore: 26,
          averageObjectiveAccuracy: 65,
          bestObjectiveScore: 26,
          bestObjectiveTotalScore: 40,
          latestObjectiveScore: 26,
          latestObjectiveTotalScore: 40,
          latestStatus: 'submitted',
          latestSubmittedAt: '2026-03-01T10:00:00Z',
          averageDurationMinutes: 120,
          latestUsedMinutes: 120,
          trendDelta: 2,
          durationRecommendation: {
            standardDurationMinutes: 180,
            recommendedDurationMinutes: 166,
            durationVersion: 'v2',
            reasonSummary: '你已完成 1 轮训练，上一轮表现稳定，本轮按第 2 轮节奏训练。',
            protectionTriggered: false,
            snapshot: { roundNo: 2, performanceLevel: 'neutral' }
          }
        },
        {
          year: 2024,
          attemptCount: 2,
          averageObjectiveScore: 20,
          averageObjectiveAccuracy: 50,
          bestObjectiveScore: 28,
          bestObjectiveTotalScore: 40,
          latestObjectiveScore: 24,
          latestObjectiveTotalScore: 40,
          latestStatus: 'submitted',
          latestSubmittedAt: '2026-02-01T10:00:00Z',
          averageDurationMinutes: 125,
          latestUsedMinutes: 122,
          trendDelta: -6,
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
      trend: []
    })
    const selectors = useMockExamLandingSelectors({
      years,
      selectedYear,
      currentSession,
      historyItems,
      statsPayload
    })

    expect(selectors.sortedYears.value).toEqual([2025, 2024, 2023])
    expect(selectors.recommendation.value).toMatchObject({
      action: 'resume',
      year: 2025
    })
    expect(selectors.selectedYearCard.value.status).toEqual({
      label: '进行中',
      tone: 'active'
    })
    expect(selectors.selectedYearCard.value.showSelectedScore).toBe(true)
    expect(selectors.selectedYearCard.value.selectedScoreText).toBe('26/40')
    expect(selectors.selectedYearHistoryRows.value).toHaveLength(0)
    expect(selectors.heroBannerActionLabel.value).toBe('继续模考')
    expect(selectors.selectedYearFocusFacts.value[0]).toMatchObject({
      label: '当前状态',
      value: '进行中',
      detail: '有未完成考试'
    })
    expect(selectors.selectedYearFocusFacts.value[1]).toMatchObject({
      label: '推荐时长',
      value: '166 分钟'
    })
    expect(selectors.selectedYearFocusFacts.value[2]).toMatchObject({
      label: '轮次',
      detail: '你已完成 1 轮训练，上一轮表现稳定，本轮按第 2 轮节奏训练。'
    })
  })

  it('uses task status as the only year-nav status and keeps non-reviewed items out of history', () => {
    const selectors = useMockExamLandingSelectors({
      years: ref([2026, 2025, 2024]),
      selectedYear: ref(2025),
      currentSession: ref(null),
      historyItems: ref([
        {
          id: 10,
          year: 2025,
          status: 'submitted',
          submittedAt: '2026-04-02T12:00:00Z',
          finalScoreReady: true,
          hasReviewed: false,
          subjectivePendingCount: 0,
          subjectiveProcessingCount: 0
        },
        {
          id: 9,
          year: 2025,
          status: 'submitted',
          submittedAt: '2026-04-01T12:00:00Z',
          finalScoreReady: true,
          hasReviewed: false,
          subjectivePendingCount: 0,
          subjectiveProcessingCount: 0
        },
        {
          id: 20,
          year: 2024,
          status: 'submitted',
          submittedAt: '2026-04-02T09:00:00Z',
          finalScoreReady: false,
          hasReviewed: false,
          subjectivePendingCount: 1,
          subjectiveProcessingCount: 0,
          subjectiveGradedCount: 0,
          subjectiveTotalCount: 1
        },
        {
          id: 19,
          year: 2024,
          status: 'submitted',
          submittedAt: '2026-04-01T09:00:00Z',
          finalScoreReady: false,
          hasReviewed: false,
          subjectivePendingCount: 1,
          subjectiveProcessingCount: 0,
          subjectiveGradedCount: 0,
          subjectiveTotalCount: 1
        },
        {
          id: 30,
          year: 2026,
          status: 'in_progress',
          startedAt: '2026-04-02T08:00:00Z',
          finalScoreReady: false,
          hasReviewed: false,
          subjectivePendingCount: 1,
          subjectiveProcessingCount: 0
        }
      ]),
      statsPayload: ref({
        overall: {
          averageObjectiveScore: 24
        },
        years: [],
        trend: []
      })
    })

    const card2025 = selectors.yearCards.value.find((item) => item.year === 2025)
    const card2024 = selectors.yearCards.value.find((item) => item.year === 2024)
    const card2026 = selectors.yearCards.value.find((item) => item.year === 2026)

    expect(card2025.status).toEqual({ label: '待复盘', tone: 'review' })
    expect(card2025.navLabel).toBe('待复盘')
    expect(card2025.navVariant).toBe('pill')
    expect(card2024.status).toEqual({ label: '批改中', tone: 'processing' })
    expect(card2024.navLabel).toBe('批改中')
    expect(card2026.status).toBeNull()
    expect(card2026.navLabel).toBe('未开始')
    expect(selectors.selectedYearHistoryRows.value).toEqual([])
  })

  it('returns only reviewed history records and hides status text for idle years', () => {
    const selectors = useMockExamLandingSelectors({
      years: ref([2025, 2024]),
      selectedYear: ref(2025),
      currentSession: ref(null),
      historyItems: ref([
        {
          id: 100,
          year: 2025,
          status: 'submitted',
          submittedAt: '2026-04-02T10:00:00Z',
          finalScoreReady: true,
          hasReviewed: true,
          objectiveScore: 30,
          objectiveTotalScore: 80,
          subjectiveAnsweredCount: 1,
          subjectiveTotalCount: 1,
          usedMinutes: 100
        },
        {
          id: 101,
          year: 2025,
          status: 'submitted',
          submittedAt: '2026-04-01T10:00:00Z',
          finalScoreReady: true,
          hasReviewed: false
        }
      ]),
      statsPayload: ref({
        overall: { averageObjectiveScore: 24 },
        years: [
          {
            year: 2024,
            attemptCount: 1,
            averageObjectiveScore: 30,
            averageObjectiveAccuracy: 60,
            bestObjectiveScore: 30,
            bestObjectiveTotalScore: 80,
            latestObjectiveScore: 30,
            latestObjectiveTotalScore: 80,
            latestSubmittedAt: '2026-04-02T10:00:00Z',
            averageDurationMinutes: 100,
            trendDelta: 0
          }
        ],
        trend: []
      })
    })

    const card2024 = selectors.yearCards.value.find((item) => item.year === 2024)

    expect(card2024.status).toBeNull()
    expect(card2024.navLabel).toBe('1 场')
    expect(card2024.showSelectedScore).toBe(false)
    expect(selectors.selectedYearHistoryRows.value).toHaveLength(1)
    expect(selectors.selectedYearHistoryRows.value[0].id).toBe(100)
    expect(selectors.selectedYearHistoryRows.value[0].resultActionLabel).toBe('查看结果')
    expect(selectors.selectedYearHistoryRows.value[0].reviewActionLabel).toBe('去复盘')
  })

  it('uses weak-performance copy instead of the old no-pressure wording', () => {
    const selectors = useMockExamLandingSelectors({
      years: ref([2025]),
      selectedYear: ref(2025),
      currentSession: ref(null),
      historyItems: ref([]),
      statsPayload: ref({
        overall: { averageObjectiveScore: 24 },
        years: [
          {
            year: 2025,
            attemptCount: 2,
            averageObjectiveScore: 20,
            averageObjectiveAccuracy: 50,
            bestObjectiveScore: 28,
            bestObjectiveTotalScore: 40,
            latestObjectiveScore: 20,
            latestObjectiveTotalScore: 40,
            latestSubmittedAt: '2026-04-02T10:00:00Z',
            averageDurationMinutes: 132,
            trendDelta: -4,
            durationRecommendation: {
              standardDurationMinutes: 180,
              recommendedDurationMinutes: 161,
              durationVersion: 'v2',
              reasonSummary: '你已完成 2 轮训练，但上一轮表现偏弱，本轮在第 3 轮基础上小幅放宽时间。',
              protectionTriggered: true,
              snapshot: { roundNo: 3, performanceLevel: 'weak' }
            }
          }
        ],
        trend: []
      })
    })

    expect(selectors.selectedYearFocusFacts.value[2].detail).toBe('留出一点时间')
  })

  it('surfaces unfinished result sessions as view-result tasks instead of startable years', () => {
    const selectors = useMockExamLandingSelectors({
      years: ref([2026]),
      selectedYear: ref(2026),
      currentSession: ref(null),
      historyHydratedOnce: ref(true),
      historyItems: ref([
        {
          id: 106,
          year: 2026,
          status: 'submitted',
          submittedAt: '2026-04-15T03:00:00Z',
          finalScoreReady: false,
          hasReviewed: true,
          subjectivePendingCount: 0,
          subjectiveProcessingCount: 0,
          subjectiveFailedCount: 1,
          subjectiveGradedCount: 0,
          subjectiveTotalCount: 1
        }
      ]),
      statsPayload: ref({
        overall: { averageObjectiveScore: 24 },
        years: [
          {
            year: 2026,
            attemptCount: 1,
            averageObjectiveScore: 20,
            averageObjectiveAccuracy: 50,
            bestObjectiveScore: 20,
            bestObjectiveTotalScore: 40,
            latestObjectiveScore: 20,
            latestObjectiveTotalScore: 40,
            latestStatus: 'submitted',
            latestSubmittedAt: '2026-04-15T03:00:00Z',
            averageDurationMinutes: 120,
            trendDelta: 0
          }
        ],
        trend: []
      })
    })

    expect(selectors.selectedYearCard.value.status).toEqual({
      label: '批改中',
      tone: 'processing'
    })
    expect(selectors.heroBannerActionMode.value).toBe('view_result')
    expect(selectors.heroBannerActionLabel.value).toBe('查看结果')
    expect(selectors.selectedYearHistoryRows.value).toEqual([])
  })

  it('keeps abandoned sessions in history without turning them into stats or review actions', () => {
    const selectors = useMockExamLandingSelectors({
      years: ref([2026]),
      selectedYear: ref(2026),
      currentSession: ref(null),
      historyHydratedOnce: ref(true),
      historyItems: ref([
        {
          id: 501,
          year: 2026,
          status: 'abandoned',
          submittedAt: '2026-04-15T03:00:00Z',
          startedAt: '2026-04-15T02:10:00Z',
          usedMinutes: 37,
          answeredCount: 12,
          totalCount: 40,
          hasReviewed: false
        }
      ]),
      statsPayload: ref({
        overall: { averageObjectiveScore: 24 },
        years: [
          {
            year: 2026,
            attemptCount: 0,
            averageObjectiveScore: 0,
            averageObjectiveAccuracy: 0,
            bestObjectiveScore: 0,
            bestObjectiveTotalScore: 0,
            latestObjectiveScore: 0,
            latestObjectiveTotalScore: 0,
            latestStatus: '',
            latestSubmittedAt: '',
            averageDurationMinutes: 0,
            trendDelta: 0
          }
        ],
        trend: []
      })
    })

    expect(selectors.selectedYearCard.value.status).toBeNull()
    expect(selectors.selectedYearCard.value.navLabel).toBe('未开始')
    expect(selectors.selectedYearHistoryRows.value).toHaveLength(1)
    expect(selectors.selectedYearHistoryRows.value[0]).toMatchObject({
      id: 501,
      isAbandoned: true,
      showActions: false,
      durationText: '已用时：37 分钟'
    })
    expect(selectors.selectedYearHistoryRows.value[0].displayDescription).toContain('放弃时间：')
    expect(selectors.selectedYearHistoryRows.value[0].tags).toEqual([{ label: '已放弃', tone: 'abandoned' }])
  })
})
