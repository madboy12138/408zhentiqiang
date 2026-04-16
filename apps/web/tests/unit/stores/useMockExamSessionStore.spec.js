import { nextTick, ref } from 'vue'

const examRepositoryMock = vi.hoisted(() => ({
  abandonExamSession: vi.fn(),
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
  return module.useMockExamSessionStore(ref(1), ref('408'))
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
    examRepositoryMock.abandonExamSession.mockReset()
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

  it('blocks manual submit when pending saves fail and exposes retry progress', async () => {
    const store = await loadStore()
    await nextTick()
    await Promise.resolve()

    examRepositoryMock.saveExamAnswer.mockRejectedValueOnce(new Error('保存作答失败，请稍后重试'))
    examRepositoryMock.submitExamSession.mockResolvedValue({
      status: 'submitted'
    })

    store.selectChoice('q1', 'A')
    const result = await store.submit()

    expect(result).toBeNull()
    expect(examRepositoryMock.submitExamSession).not.toHaveBeenCalled()
    expect(store.submitSaveProgress.value.failedUids).toEqual(['q1'])
    expect(store.saveErrorText.value).toContain('未同步')
  })

  it('allows timed-out auto submit to continue when partial saves are allowed', async () => {
    const store = await loadStore()
    await nextTick()
    await Promise.resolve()

    examRepositoryMock.saveExamAnswer.mockRejectedValueOnce(new Error('保存作答失败，请稍后重试'))
    examRepositoryMock.submitExamSession.mockResolvedValue({
      status: 'submitted'
    })

    store.selectChoice('q1', 'A')
    const result = await store.submit({ allowPartialSaves: true })

    expect(result).toEqual({ status: 'submitted' })
    expect(examRepositoryMock.submitExamSession).toHaveBeenCalledWith(1, '408')
  })

  it('blocks abandon when pending saves fail', async () => {
    const store = await loadStore()
    await nextTick()
    await Promise.resolve()

    examRepositoryMock.saveExamAnswer.mockRejectedValueOnce(new Error('保存作答失败，请稍后重试'))
    examRepositoryMock.abandonExamSession.mockResolvedValue({
      status: 'abandoned'
    })

    store.selectChoice('q1', 'A')
    const result = await store.abandon()

    expect(result).toBeNull()
    expect(examRepositoryMock.abandonExamSession).not.toHaveBeenCalled()
    expect(store.submitSaveProgress.value.failedUids).toEqual(['q1'])
    expect(store.saveErrorText.value).toContain('未同步')
  })

  it('abandons the session after flushing pending saves', async () => {
    const store = await loadStore()
    await nextTick()
    await Promise.resolve()

    examRepositoryMock.saveExamAnswer.mockResolvedValueOnce({
      savedAt: '2026-03-26T10:00:03Z',
      answer: {
        questionUid: 'q1',
        selectedOption: 'A',
        subjectiveAnswer: '',
        isMarked: false
      }
    })
    examRepositoryMock.abandonExamSession.mockResolvedValue({
      status: 'abandoned'
    })

    store.selectChoice('q1', 'A')
    const result = await store.abandon()

    expect(result).toEqual({ status: 'abandoned' })
    expect(examRepositoryMock.abandonExamSession).toHaveBeenCalledWith(1, '408')
    expect(store.session.value.status).toBe('abandoned')
  })
})
