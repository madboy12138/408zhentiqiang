import { nextTick, ref } from 'vue'

const examRepositoryMock = vi.hoisted(() => ({
  fetchExamSessionDetail: vi.fn(),
  saveExamAnswer: vi.fn(),
  submitExamSession: vi.fn(),
  uploadExamSubjectiveAnswerImage: vi.fn()
}))

vi.mock('../../../src/repositories/examRepository.js', () => examRepositoryMock)

function deferred() {
  let resolve
  let reject
  const promise = new Promise((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

async function loadStore() {
  vi.resetModules()
  const module = await import('../../../src/stores/useMockExamSessionStore.js')
  return module.useMockExamSessionStore(ref(1))
}

async function flushTimers() {
  await vi.runOnlyPendingTimersAsync()
  await Promise.resolve()
  await nextTick()
}

describe('useMockExamSessionStore', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    examRepositoryMock.fetchExamSessionDetail.mockReset()
    examRepositoryMock.saveExamAnswer.mockReset()
    examRepositoryMock.submitExamSession.mockReset()
    examRepositoryMock.uploadExamSubjectiveAnswerImage.mockReset()
    examRepositoryMock.fetchExamSessionDetail.mockResolvedValue({
      session: {
        id: 1,
        status: 'in_progress',
        expiresAt: new Date(Date.now() + 60_000).toISOString()
      },
      items: [
        {
          questionUid: 'q1',
          type: 'choice',
          options: [
            { key: 'A', text: 'A' },
            { key: 'B', text: 'B' }
          ]
        }
      ],
      answers: [],
      serverNow: new Date().toISOString()
    })
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('keeps the latest local answer when an older save response returns last', async () => {
    const store = await loadStore()
    await nextTick()
    await Promise.resolve()

    const firstSave = deferred()
    const secondSave = deferred()
    examRepositoryMock.saveExamAnswer
      .mockImplementationOnce(() => firstSave.promise)
      .mockImplementationOnce(() => secondSave.promise)

    store.selectChoice('q1', 'A')
    await flushTimers()

    store.selectChoice('q1', 'B')
    await flushTimers()

    secondSave.resolve({
      savedAt: '2026-03-26T10:00:02Z',
      answer: {
        questionUid: 'q1',
        selectedOption: 'B',
        subjectiveAnswer: '',
        isMarked: false
      }
    })
    await Promise.resolve()
    await nextTick()

    firstSave.resolve({
      savedAt: '2026-03-26T10:00:01Z',
      answer: {
        questionUid: 'q1',
        selectedOption: 'A',
        subjectiveAnswer: '',
        isMarked: false
      }
    })
    await Promise.resolve()
    await nextTick()

    expect(store.currentAnswer.value.selectedOption).toBe('B')
    expect(store.currentSaveState.value).toBe('saved')
  })

  it('preserves the newer local answer when an older save request fails after a later edit', async () => {
    const store = await loadStore()
    await nextTick()
    await Promise.resolve()

    const firstSave = deferred()
    const secondSave = deferred()
    examRepositoryMock.saveExamAnswer
      .mockImplementationOnce(() => firstSave.promise)
      .mockImplementationOnce(() => secondSave.promise)

    store.selectChoice('q1', 'A')
    await flushTimers()

    store.selectChoice('q1', 'B')
    await flushTimers()

    firstSave.reject(new Error('保存作答失败，请稍后重试'))
    await Promise.resolve()
    await nextTick()

    secondSave.resolve({
      savedAt: '2026-03-26T10:00:03Z',
      answer: {
        questionUid: 'q1',
        selectedOption: 'B',
        subjectiveAnswer: '',
        isMarked: false
      }
    })
    await Promise.resolve()
    await nextTick()

    expect(store.currentAnswer.value.selectedOption).toBe('B')
    expect(store.saveErrorText.value).toBe('')
    expect(store.currentSaveState.value).toBe('saved')
  })
})
