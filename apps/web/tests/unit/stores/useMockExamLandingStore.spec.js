const examRepositoryMock = vi.hoisted(() => ({
  createExamSession: vi.fn(),
  fetchExamLandingData: vi.fn()
}))

const examStatsStoreMock = vi.hoisted(() => ({
  loading: { value: false },
  errorText: { value: '' },
  statsPayload: { value: null },
  applyPayload: vi.fn(),
  reset: vi.fn(),
  setError: vi.fn()
}))

vi.mock('../../../src/repositories/examRepository.js', () => examRepositoryMock)
vi.mock('../../../src/stores/useExamStatsStore.js', () => ({
  useExamStatsStore: () => examStatsStoreMock
}))

async function loadMockExamLandingStore() {
  vi.resetModules()
  const module = await import('../../../src/stores/useMockExamLandingStore.js')
  return module.useMockExamLandingStore()
}

describe('useMockExamLandingStore', () => {
  beforeEach(() => {
    examRepositoryMock.createExamSession.mockReset()
    examRepositoryMock.fetchExamLandingData.mockReset()
    examStatsStoreMock.applyPayload.mockReset()
    examStatsStoreMock.reset.mockReset()
    examStatsStoreMock.setError.mockReset()
    examStatsStoreMock.loading.value = false
    examStatsStoreMock.errorText.value = ''
    examStatsStoreMock.statsPayload.value = null
  })

  it('maps grading conflicts to result navigation', async () => {
    const store = await loadMockExamLandingStore()
    examRepositoryMock.createExamSession.mockRejectedValue({
      status: 409,
      message: '该年份上一轮主观题仍在批改中，请等待结果更新后再开始下一轮。',
      sessionId: 106,
      conflictReason: 'view_result'
    })
    examRepositoryMock.fetchExamLandingData.mockResolvedValue({
      currentSession: null,
      historyItems: [],
      overviewStats: null,
      examStats: null
    })

    const result = await store.startExam(2026, '396')

    expect(result).toEqual({
      sessionId: 106,
      destination: 'result'
    })
    expect(store.actionErrorText.value).toBe('')
  })

  it('maps resume conflicts to dialog state instead of immediate navigation', async () => {
    const store = await loadMockExamLandingStore()
    examRepositoryMock.createExamSession.mockRejectedValue({
      status: 409,
      message: '已有未完成考试',
      sessionId: 88,
      conflictReason: 'resume_session'
    })
    examRepositoryMock.fetchExamLandingData.mockResolvedValue({
      currentSession: {
        id: 88,
        year: 2025,
        usedMinutes: 37
      },
      historyItems: [],
      overviewStats: null,
      examStats: null
    })

    const result = await store.startExam(2024, '408')

    expect(result).toEqual({
      sessionId: 88,
      destination: 'resume_conflict',
      conflictSession: {
        id: 88,
        year: 2025,
        usedMinutes: 37
      }
    })
    expect(store.actionErrorText.value).toBe('')
  })

  it('maps review conflicts to review navigation', async () => {
    const store = await loadMockExamLandingStore()
    examRepositoryMock.createExamSession.mockRejectedValue({
      status: 409,
      message: '该年份上一轮结果已生成，请先完成复盘后再开始下一轮。',
      sessionId: 303,
      conflictReason: 'review_required'
    })
    examRepositoryMock.fetchExamLandingData.mockResolvedValue({
      currentSession: null,
      historyItems: [],
      overviewStats: null,
      examStats: null
    })

    const result = await store.startExam(2026, '408')

    expect(result).toEqual({
      sessionId: 303,
      destination: 'review'
    })
    expect(store.actionErrorText.value).toBe('')
  })
})
