import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, ref } from 'vue'

vi.mock('../../../src/utils/questionBankSync.js', () => ({
  subscribeQuestionBankUpdates: vi.fn(() => vi.fn())
}))

async function mountComposable(factory) {
  const el = document.createElement('div')
  document.body.appendChild(el)
  let exposed
  const app = createApp({
    setup() {
      exposed = factory()
      return () => null
    }
  })
  app.mount(el)
  await Promise.resolve()
  return {
    exposed,
    unmount() {
      app.unmount()
      el.remove()
    }
  }
}

describe('useQuestionBankLoader', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('loads the selected subject first and delays known-year warmup', async () => {
    const store = {
      years: ref([2026, 2025, 2024]),
      requestStateByYear: {},
      initYears: vi.fn().mockResolvedValue([2026, 2025, 2024]),
      ensureSubject: vi.fn().mockResolvedValue([]),
      ensureYear: vi.fn(async (year) => {
        store.requestStateByYear[year] = 'success'
        return []
      })
    }

    const { useQuestionBankLoader } = await import('../../../src/composables/useQuestionBankLoader.js')
    const mounted = await mountComposable(() =>
      useQuestionBankLoader({
        questionBankStore: store,
        selectedSubject: ref('ds'),
        ensureSelectedYear: false,
        warmupConcurrency: 2
      })
    )

    await Promise.resolve()

    expect(store.initYears).toHaveBeenCalled()
    expect(store.ensureSubject).toHaveBeenCalledWith('ds')
    expect(store.ensureYear).not.toHaveBeenCalled()

    await vi.advanceTimersByTimeAsync(600)

    expect(store.ensureYear).toHaveBeenCalledTimes(3)
    mounted.unmount()
  })
})
