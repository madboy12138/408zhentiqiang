import { createApp, nextTick } from 'vue'

const examRepositoryState = vi.hoisted(() => ({
  buildExamStreamUrl: vi.fn((token) => `http://test.local/stream?token=${token}`),
  createExamStreamToken: vi.fn()
}))

vi.mock('../../../src/repositories/examRepository.js', () => ({
  buildExamStreamUrl: examRepositoryState.buildExamStreamUrl,
  createExamStreamToken: examRepositoryState.createExamStreamToken
}))

function createDeferred() {
  let resolve
  let reject
  const promise = new Promise((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

async function flushPromises() {
  await Promise.resolve()
  await Promise.resolve()
  await nextTick()
}

async function mountComposable(factory) {
  let exposed
  const el = document.createElement('div')
  document.body.appendChild(el)
  const app = createApp({
    setup() {
      exposed = factory()
      return () => null
    }
  })
  app.mount(el)
  await flushPromises()
  return {
    exposed,
    async unmount() {
      app.unmount()
      el.remove()
      await flushPromises()
    }
  }
}

describe('useExamEventStream', () => {
  const eventSourceInstances = []

  class MockEventSource {
    constructor(url) {
      this.url = url
      this.listeners = new Map()
      this.closed = false
      this.close = vi.fn(() => {
        this.closed = true
      })
      this.onerror = null
      eventSourceInstances.push(this)
    }

    addEventListener(type, handler) {
      const handlers = this.listeners.get(type) || []
      handlers.push(handler)
      this.listeners.set(type, handlers)
    }

    dispatch(type, payload = null) {
      for (const handler of this.listeners.get(type) || []) {
        handler({
          type,
          data: payload == null ? '' : JSON.stringify(payload)
        })
      }
    }
  }

  beforeEach(() => {
    vi.useFakeTimers()
    eventSourceInstances.length = 0
    examRepositoryState.buildExamStreamUrl.mockClear()
    examRepositoryState.createExamStreamToken.mockReset()
    globalThis.EventSource = MockEventSource
  })

  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('closes the existing stream when the next subscription is invalid', async () => {
    examRepositoryState.createExamStreamToken.mockResolvedValue({
      token: 'token-1'
    })

    const { useExamEventStream } = await import('../../../src/composables/useExamEventStream.js')
    const mounted = await mountComposable(() => useExamEventStream())

    await mounted.exposed.connect({
      channel: 'landing_year',
      examCode: '396',
      year: 2026
    })
    await flushPromises()

    expect(eventSourceInstances).toHaveLength(1)

    await mounted.exposed.connect(null)
    await flushPromises()

    expect(eventSourceInstances[0].close).toHaveBeenCalledTimes(1)
    expect(examRepositoryState.createExamStreamToken).toHaveBeenCalledTimes(1)

    await mounted.unmount()
  })

  it('retries after token creation fails', async () => {
    examRepositoryState.createExamStreamToken
      .mockRejectedValueOnce(new Error('token failed'))
      .mockResolvedValueOnce({ token: 'token-retry' })

    const { useExamEventStream } = await import('../../../src/composables/useExamEventStream.js')
    const mounted = await mountComposable(() => useExamEventStream({ reconnectDelayMs: 3000 }))

    await mounted.exposed.connect({
      channel: 'landing_year',
      examCode: '396',
      year: 2026
    })
    await flushPromises()

    expect(eventSourceInstances).toHaveLength(0)

    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()

    expect(examRepositoryState.createExamStreamToken).toHaveBeenCalledTimes(2)
    expect(eventSourceInstances).toHaveLength(1)
    expect(eventSourceInstances[0].url).toContain('token-retry')

    await mounted.unmount()
  })

  it('reconnects when the EventSource reports an error', async () => {
    examRepositoryState.createExamStreamToken
      .mockResolvedValueOnce({ token: 'token-1' })
      .mockResolvedValueOnce({ token: 'token-2' })

    const { useExamEventStream } = await import('../../../src/composables/useExamEventStream.js')
    const mounted = await mountComposable(() => useExamEventStream({ reconnectDelayMs: 3000 }))

    await mounted.exposed.connect({
      channel: 'session_result',
      examCode: '408',
      sessionId: 12
    })
    await flushPromises()

    eventSourceInstances[0].onerror?.()
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()

    expect(eventSourceInstances[0].close).toHaveBeenCalledTimes(1)
    expect(eventSourceInstances).toHaveLength(2)
    expect(eventSourceInstances[1].url).toContain('token-2')

    await mounted.unmount()
  })

  it('cancels pending reconnects after disconnect and unmount', async () => {
    examRepositoryState.createExamStreamToken.mockResolvedValue({
      token: 'token-1'
    })

    const { useExamEventStream } = await import('../../../src/composables/useExamEventStream.js')
    const mounted = await mountComposable(() => useExamEventStream({ reconnectDelayMs: 3000 }))

    await mounted.exposed.connect({
      channel: 'session_result',
      examCode: '408',
      sessionId: 12
    })
    await flushPromises()

    eventSourceInstances[0].onerror?.()
    mounted.exposed.disconnect()
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()

    expect(examRepositoryState.createExamStreamToken).toHaveBeenCalledTimes(1)

    eventSourceInstances[0].onerror?.()
    await mounted.unmount()
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()

    expect(examRepositoryState.createExamStreamToken).toHaveBeenCalledTimes(1)
  })

  it('ignores stale token responses once a newer connect call wins', async () => {
    const firstToken = createDeferred()
    const secondToken = createDeferred()
    examRepositoryState.createExamStreamToken
      .mockReturnValueOnce(firstToken.promise)
      .mockReturnValueOnce(secondToken.promise)

    const { useExamEventStream } = await import('../../../src/composables/useExamEventStream.js')
    const mounted = await mountComposable(() => useExamEventStream())

    void mounted.exposed.connect({
      channel: 'landing_year',
      examCode: '408',
      year: 2026
    })
    void mounted.exposed.connect({
      channel: 'landing_year',
      examCode: '396',
      year: 2026
    })

    firstToken.resolve({ token: 'stale-token' })
    await flushPromises()
    expect(eventSourceInstances).toHaveLength(0)

    secondToken.resolve({ token: 'fresh-token' })
    await flushPromises()

    expect(eventSourceInstances).toHaveLength(1)
    expect(eventSourceInstances[0].url).toContain('fresh-token')

    await mounted.unmount()
  })
})
