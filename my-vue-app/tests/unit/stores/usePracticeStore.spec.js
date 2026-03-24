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

    store.setChoiceFor(targetQuestion, 'A', 2024)
    const accepted = store.submitForQuestion(targetQuestion, wrongMarker, {
      fallbackYear: 2024,
      isLoggedIn: false
    })

    expect(accepted).toBe(true)
    expect(wrongMarker).toHaveBeenCalledWith(targetQuestion)
    expect(store.selectedOptionFor(targetQuestion, 2024)).toBe('A')
    expect(store.submittedFor(targetQuestion, 2024)).toBe(true)
    expect(store.analysisVisibleFor(targetQuestion, 2024)).toBe(true)
    expect(store.questionStatus['practice-q-1']).toBe('wrong')
  })

  it('persists subjective drafts locally and clears them after submit', async () => {
    const store = await loadPracticeStore()
    const targetQuestion = question({
      id: 2,
      questionUid: 'practice-q-2',
      type: 'subjective'
    })

    store.setSubjectiveDraftFor(targetQuestion, '  先列步骤，再作答  ', 2024)
    expect(store.subjectiveDraftFor(targetQuestion, 2024)).toBe('  先列步骤，再作答  ')
    expect(localStorage.getItem('question.subjective-drafts.v1')).toContain('practice-q-2')

    const accepted = store.submitForQuestion(targetQuestion, vi.fn(), {
      fallbackYear: 2024,
      isLoggedIn: false
    })

    expect(accepted).toBe(true)
    expect(store.subjectiveDraftFor(targetQuestion, 2024)).toBe('')
    expect(store.subjectiveAnswerFor(targetQuestion, 2024)).toBe('先列步骤，再作答')
    expect(localStorage.getItem('question.subjective-drafts.v1')).toBeNull()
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
        fallbackYear: 2024,
        isLoggedIn: false
      })
    ).toBe(false)

    store.setSubjectiveDraftFor(subjectiveQuestion, '   ', 2024)
    expect(
      store.submitForQuestion(subjectiveQuestion, vi.fn(), {
        fallbackYear: 2024,
        isLoggedIn: false
      })
    ).toBe(false)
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

    store.setChoiceFor(targetQuestion, 'A', 2024)
    const accepted = store.submitForQuestion(targetQuestion, vi.fn(), {
      fallbackYear: 2024,
      isLoggedIn: true
    })

    expect(accepted).toBe(true)

    await Promise.resolve()
    await Promise.resolve()

    expect(store.selectedOptionFor(targetQuestion, 2024)).toBe('B')
    expect(store.questionStatus['practice-q-1']).toBe('correct')
    expect(store.submissionMetaFor(targetQuestion, 2024)).toEqual({
      questionType: 'choice',
      attemptCount: 3,
      submittedAt: 123456789
    })
  })
})
