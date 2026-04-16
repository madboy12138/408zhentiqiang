const answerRepositoryMock = vi.hoisted(() => ({
  fetchAnswerSubmissions: vi.fn(),
  submitAnswerRecord: vi.fn()
}))

vi.mock('../../../src/repositories/answerRepository.js', () => answerRepositoryMock)

async function loadPracticeStore() {
  vi.resetModules()
  const module = await import('../../../src/stores/usePracticeStore.js')
  return module.usePracticeStore()
}

function question(overrides = {}) {
  return {
    id: 1,
    year: 2024,
    questionUid: 'practice-q-1',
    type: 'choice',
    answer: 'B',
    ...overrides
  }
}

describe('usePracticeStore', () => {
  beforeEach(() => {
    answerRepositoryMock.fetchAnswerSubmissions.mockReset()
    answerRepositoryMock.submitAnswerRecord.mockReset()
  })

  it('submits choice questions and auto-marks wrong answers through registry hooks', async () => {
    const store = await loadPracticeStore()
    const wrongMarker = vi.fn()
    const targetQuestion = question()

    store.setChoiceFor(targetQuestion, 'A')
    const accepted = store.submitForQuestion(targetQuestion, wrongMarker, {
      isLoggedIn: false
    })

    expect(accepted).toBe(true)
    expect(wrongMarker).toHaveBeenCalledWith(targetQuestion)
    expect(store.selectedOptionFor(targetQuestion)).toBe('A')
    expect(store.submittedFor(targetQuestion)).toBe(true)
    expect(store.analysisVisibleFor(targetQuestion)).toBe(true)
    expect(store.questionStatus['practice-q-1']).toBe('wrong')
  })

  it('persists subjective drafts locally and clears them after submit', async () => {
    const store = await loadPracticeStore()
    const targetQuestion = question({
      id: 2,
      questionUid: 'practice-q-2',
      type: 'subjective'
    })

    store.setSubjectiveDraftFor(targetQuestion, '  先列步骤，再作答  ', '408')
    expect(store.subjectiveDraftFor(targetQuestion, '408')).toBe('  先列步骤，再作答  ')
    expect(localStorage.getItem('question.subjective-drafts.v2')).toContain('practice-q-2')

    const accepted = store.submitForQuestion(targetQuestion, vi.fn(), {
      examCode: '408',
      isLoggedIn: false
    })

    expect(accepted).toBe(true)
    expect(store.subjectiveDraftFor(targetQuestion, '408')).toBe('')
    expect(store.subjectiveAnswerFor(targetQuestion)).toBe('先列步骤，再作答')
    expect(localStorage.getItem('question.subjective-drafts.v2')).toBeNull()
  })

  it('rejects empty submissions via registry validation', async () => {
    const store = await loadPracticeStore()
    const choiceQuestion = question()
    const subjectiveQuestion = question({
      id: 3,
      questionUid: 'practice-q-3',
      type: 'subjective'
    })

    expect(
      store.submitForQuestion(choiceQuestion, vi.fn(), {
        isLoggedIn: false
      })
    ).toBe(false)

    store.setSubjectiveDraftFor(subjectiveQuestion, '   ', '408')
    expect(
      store.submitForQuestion(subjectiveQuestion, vi.fn(), {
        examCode: '408',
        isLoggedIn: false
      })
    ).toBe(false)
  })

  it('does not create unscoped drafts when examCode is missing', async () => {
    const store = await loadPracticeStore()
    const targetQuestion = question({
      id: 4,
      questionUid: 'practice-q-4',
      type: 'subjective'
    })

    store.setSubjectiveDraftFor(targetQuestion, 'draft without exam')

    expect(store.subjectiveDraftFor(targetQuestion)).toBe('')
    expect(localStorage.getItem('question.subjective-drafts.v2')).toBeNull()
  })

  it('lets server-side submission payload overwrite local optimistic state', async () => {
    const store = await loadPracticeStore()
    const targetQuestion = question()

    answerRepositoryMock.submitAnswerRecord.mockResolvedValue({
      year: 2024,
      questionId: 1,
      questionUid: 'practice-q-1',
      questionType: 'choice',
      selectedOption: 'B',
      isCorrect: true,
      attemptCount: 3,
      submittedAt: 123456789
    })

    store.setChoiceFor(targetQuestion, 'A')
    const accepted = store.submitForQuestion(targetQuestion, vi.fn(), {
      isLoggedIn: true
    })

    expect(accepted).toBe(true)

    await Promise.resolve()
    await Promise.resolve()

    expect(store.selectedOptionFor(targetQuestion)).toBe('B')
    expect(store.questionStatus['practice-q-1']).toBe('correct')
    expect(store.submissionMetaFor(targetQuestion)).toEqual({
      questionType: 'choice',
      attemptCount: 3,
      submittedAt: 123456789
    })
    expect(store.submissionSyncStateFor(targetQuestion)).toBe('synced')
  })

  it('exposes failed submission sync and retries the preserved payload', async () => {
    const store = await loadPracticeStore()
    const targetQuestion = question()

    answerRepositoryMock.submitAnswerRecord
      .mockRejectedValueOnce(new Error('网络断开'))
      .mockResolvedValueOnce({
        year: 2024,
        questionId: 1,
        questionUid: 'practice-q-1',
        questionType: 'choice',
        selectedOption: 'A',
        isCorrect: false,
        attemptCount: 2,
        submittedAt: 987654321
      })

    store.setChoiceFor(targetQuestion, 'A')
    const accepted = store.submitForQuestion(targetQuestion, vi.fn(), {
      isLoggedIn: true
    })

    expect(accepted).toBe(true)
    expect(store.submissionSyncStateFor(targetQuestion)).toBe('syncing')

    await Promise.resolve()
    await Promise.resolve()

    expect(store.submissionSyncStateFor(targetQuestion)).toBe('failed')
    expect(store.submissionSyncErrorFor(targetQuestion)).toBe('网络断开')

    await store.retrySubmissionForQuestion(targetQuestion)

    expect(store.submissionSyncStateFor(targetQuestion)).toBe('synced')
    expect(store.submissionMetaFor(targetQuestion)).toEqual({
      questionType: 'choice',
      attemptCount: 2,
      submittedAt: 987654321
    })
  })
})
