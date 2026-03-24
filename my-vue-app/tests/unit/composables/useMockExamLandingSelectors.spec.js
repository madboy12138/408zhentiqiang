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
          trendDelta: 2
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
          trendDelta: -6
        }
      ],
      trend: []
    })
    const showAllCrossYearHistory = ref(false)

    const selectors = useMockExamLandingSelectors({
      years,
      selectedYear,
      currentSession,
      historyItems,
      statsPayload,
      showAllCrossYearHistory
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
    expect(selectors.visibleCrossYearHistoryRows.value).toHaveLength(4)

    showAllCrossYearHistory.value = true
    expect(selectors.visibleCrossYearHistoryRows.value).toHaveLength(4)
    expect(selectors.heroBannerActionLabel.value).toBe('继续当前考试')
  })
})
