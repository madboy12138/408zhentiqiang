import { ref } from 'vue'
import { useMockExamLandingSelectors } from '../../../src/composables/useMockExamLandingSelectors'

function createSelectors({
  selectedYear = 2025,
  currentSession = null,
  historyHydratedOnce = false,
  cachedHeroSnapshot = null
} = {}) {
  return useMockExamLandingSelectors({
    years: ref([selectedYear]),
    selectedYear: ref(selectedYear),
    currentSession: ref(currentSession),
    historyItems: ref([]),
    statsPayload: ref(null),
    historyHydratedOnce: ref(historyHydratedOnce),
    cachedHeroSnapshot: ref(cachedHeroSnapshot)
  })
}

describe('useMockExamLandingSelectors snapshot fallback', () => {
  it('reuses the cached hero snapshot before history hydration when the year matches', () => {
    const selectors = createSelectors({
      selectedYear: 2025,
      historyHydratedOnce: false,
      cachedHeroSnapshot: {
        year: 2025,
        actionMode: 'view_result',
        summaryText: 'snapshot summary',
        bannerText: 'snapshot banner'
      }
    })

    expect(selectors.selectedYearSummary.value).toBe('snapshot summary')
    expect(selectors.heroBannerText.value).toBe('snapshot banner')
    expect(selectors.heroBannerActionMode.value).toBe('view_result')
    expect(selectors.heroBannerActionLabel.value).toBe('查看结果')
  })

  it('ignores a cached hero snapshot when the year does not match', () => {
    const selectors = createSelectors({
      selectedYear: 2025,
      historyHydratedOnce: false,
      cachedHeroSnapshot: {
        year: 2024,
        actionMode: 'review',
        summaryText: 'snapshot summary',
        bannerText: 'snapshot banner'
      }
    })

    expect(selectors.selectedYearSummary.value).toBe('')
    expect(selectors.heroBannerText.value).toBe('')
    expect(selectors.heroBannerActionMode.value).toBe('pending')
    expect(selectors.heroBannerActionLabel.value).toBe('开始 2025 年模考')
  })

  it('keeps an active session above the cached hero snapshot', () => {
    const selectors = createSelectors({
      selectedYear: 2025,
      currentSession: {
        id: 18,
        year: 2025,
        usedMinutes: 48
      },
      historyHydratedOnce: false,
      cachedHeroSnapshot: {
        year: 2025,
        actionMode: 'review',
        summaryText: 'snapshot summary',
        bannerText: 'snapshot banner'
      }
    })

    expect(selectors.selectedYearSummary.value).toBe('已作答 48 分钟，先完成本场。')
    expect(selectors.heroBannerText.value).toBe('2025 年仍在进行中。先完成本场。')
    expect(selectors.heroBannerActionMode.value).toBe('resume')
    expect(selectors.heroBannerActionLabel.value).toBe('继续模考')
  })

  it('stops relying on the cached hero snapshot after history hydration completes', () => {
    const selectors = createSelectors({
      selectedYear: 2025,
      historyHydratedOnce: true,
      cachedHeroSnapshot: {
        year: 2025,
        actionMode: 'review',
        summaryText: 'snapshot summary',
        bannerText: 'snapshot banner'
      }
    })

    expect(selectors.selectedYearSummary.value).toBe('2025 年还没有记录，先做首场。')
    expect(selectors.heroBannerText.value).toBe('2025 年还没有记录，先开始。')
    expect(selectors.heroBannerActionMode.value).toBe('start')
    expect(selectors.heroBannerActionLabel.value).toBe('开始 2025 年模考')
  })
})
