const examRepositoryMock = vi.hoisted(() => ({
  fetchExamYearlyStats: vi.fn()
}))

vi.mock('../../../src/repositories/examRepository.js', () => examRepositoryMock)

async function loadExamStatsStore() {
  vi.resetModules()
  const module = await import('../../../src/stores/useExamStatsStore.js')
  return module.useExamStatsStore()
}

describe('useExamStatsStore', () => {
  beforeEach(() => {
    examRepositoryMock.fetchExamYearlyStats.mockReset()
  })

  it('deduplicates concurrent load requests', async () => {
    const store = await loadExamStatsStore()
    let resolveRequest
    examRepositoryMock.fetchExamYearlyStats.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveRequest = resolve
        })
    )

    const firstLoad = store.load()
    const secondLoad = store.load()

    expect(examRepositoryMock.fetchExamYearlyStats).toHaveBeenCalledTimes(1)

    resolveRequest({ overall: { endedSessionCount: 2 }, years: [], trend: [] })

    await expect(firstLoad).resolves.toMatchObject({ overall: { endedSessionCount: 2 } })
    await expect(secondLoad).resolves.toMatchObject({ overall: { endedSessionCount: 2 } })
  })

  it('supports force refresh even when cached data exists', async () => {
    const store = await loadExamStatsStore()
    examRepositoryMock.fetchExamYearlyStats
      .mockResolvedValueOnce({ overall: { endedSessionCount: 1 }, years: [], trend: [] })
      .mockResolvedValueOnce({ overall: { endedSessionCount: 5 }, years: [], trend: [] })

    await store.load()
    const refreshed = await store.load({ force: true })

    expect(examRepositoryMock.fetchExamYearlyStats).toHaveBeenCalledTimes(2)
    expect(refreshed.overall.endedSessionCount).toBe(5)
    expect(store.statsPayload.value.overall.endedSessionCount).toBe(5)
  })

  it('resets cached payload and request state', async () => {
    const store = await loadExamStatsStore()
    examRepositoryMock.fetchExamYearlyStats.mockResolvedValue({
      overall: { endedSessionCount: 3 },
      years: [],
      trend: []
    })

    await store.load()
    store.reset()

    expect(store.statsPayload.value).toBeNull()
    expect(store.loading.value).toBe(false)
    expect(store.errorText.value).toBe('')
  })
})
