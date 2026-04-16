const questionRepositoryMock = vi.hoisted(() => ({
  fetchQuestionYears: vi.fn(),
  fetchQuestionsBySection: vi.fn(),
  fetchQuestionsByUids: vi.fn(),
  fetchQuestionsByYear: vi.fn()
}))

vi.mock('../../../src/repositories/questionRepository.js', () => questionRepositoryMock)

async function loadStore() {
  vi.resetModules()
  const module = await import('../../../src/stores/useQuestionBankStore.js')
  return module.useQuestionBankStore()
}

describe('useQuestionBankStore', () => {
  beforeEach(() => {
    questionRepositoryMock.fetchQuestionYears.mockReset()
    questionRepositoryMock.fetchQuestionsBySection.mockReset()
    questionRepositoryMock.fetchQuestionsByUids.mockReset()
    questionRepositoryMock.fetchQuestionsByYear.mockReset()
  })

  it('does not leak the previous exam cache when examCode is omitted', async () => {
    const store = await loadStore()

    questionRepositoryMock.fetchQuestionsByYear.mockResolvedValue([
      {
        id: 1,
        year: 2024,
        examCode: '408',
        questionUid: 'q-1'
      }
    ])

    await store.ensureYear(2024, { examCode: '408' })

    expect(store.getQuestionsByYearCached(2024, '408')).toEqual([
      expect.objectContaining({
        examCode: '408',
        questionUid: 'q-1'
      })
    ])
    expect(store.getQuestionsByYearCached(2024)).toEqual([])
  })

  it('does not request question years when examCode is blank', async () => {
    const store = await loadStore()

    await expect(store.initYears(null, '')).resolves.toEqual([])
    expect(questionRepositoryMock.fetchQuestionYears).not.toHaveBeenCalled()
    expect(store.activeExamCode.value).toBe('')
  })
})
