import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, ref } from 'vue'

const questionBankSyncState = vi.hoisted(() => ({
  handler: null,
  unsubscribe: vi.fn()
}))

vi.mock('../../../src/utils/questionBankSync.js', () => ({
  subscribeQuestionBankUpdates: vi.fn((handler) => {
    questionBankSyncState.handler = handler
    return questionBankSyncState.unsubscribe
  })
}))

async function flushPromises() {
  await Promise.resolve()
  await Promise.resolve()
}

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

describe('useQuestionBankLoader', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    questionBankSyncState.handler = null
    questionBankSyncState.unsubscribe.mockReset()
  })

  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('loads the selected subject first and delays known-year warmup with examCode forwarding', async () => {
    const selectedYear = ref(2026)
    const store = {
      years: ref([2026, 2025, 2024]),
      requestStateByYear: {},
      initYears: vi.fn().mockResolvedValue([2026, 2025, 2024]),
      ensureSubject: vi.fn().mockResolvedValue([]),
      ensureYear: vi.fn(async (year, options = {}) => {
        store.requestStateByYear[`${options.examCode || ''}::${year}`] = 'success'
        return []
      })
    }

    const { useQuestionBankLoader } = await import('../../../src/composables/useQuestionBankLoader.js')
    const mounted = await mountComposable(() =>
      useQuestionBankLoader({
        questionBankStore: store,
        selectedYear,
        selectedExamCode: ref('396'),
        selectedSubject: ref('writing'),
        ensureSelectedYear: false,
        warmupConcurrency: 2
      })
    )

    expect(store.initYears).toHaveBeenCalledWith(selectedYear, '396')
    expect(store.ensureSubject).toHaveBeenCalledWith('writing', { examCode: '396' })
    expect(store.ensureYear).not.toHaveBeenCalled()

    await vi.advanceTimersByTimeAsync(600)
    await flushPromises()

    expect(store.ensureYear).toHaveBeenCalledTimes(3)
    expect(store.ensureYear).toHaveBeenNthCalledWith(1, 2026, { examCode: '396' })
    expect(store.ensureYear).toHaveBeenNthCalledWith(2, 2025, { examCode: '396' })
    expect(store.ensureYear).toHaveBeenNthCalledWith(3, 2024, { examCode: '396' })

    await mounted.unmount()
  })

  it('refreshes affected years on question-bank updates and forwards the active examCode', async () => {
    const refreshAffectedYears = vi.fn()
    const store = {
      years: ref([2026, 2025]),
      requestStateByYear: {
        '333::2026': 'success'
      },
      initYears: vi.fn().mockResolvedValue([2026, 2025]),
      ensureSubject: vi.fn().mockResolvedValue([]),
      ensureYear: vi.fn().mockResolvedValue([])
    }

    const { useQuestionBankLoader } = await import('../../../src/composables/useQuestionBankLoader.js')
    const mounted = await mountComposable(() =>
      useQuestionBankLoader({
        questionBankStore: store,
        selectedYear: ref(2026),
        selectedExamCode: ref('333'),
        selectedSubject: ref('principles'),
        refreshAffectedYears
      })
    )

    questionBankSyncState.handler?.({
      affectedYears: [2025]
    })
    await flushPromises()

    expect(store.initYears).toHaveBeenLastCalledWith(expect.any(Object), '333')
    expect(refreshAffectedYears).toHaveBeenCalledWith([2025], {
      examCode: '333'
    })

    await mounted.unmount()
  })

  it('ensures the visible selected year and cancels timers on unmount', async () => {
    const selectedYear = ref(2026)
    const selectedExamCode = ref('408')
    const store = {
      years: ref([2026, 2025, 2024]),
      requestStateByYear: {
        '408::2026': 'success'
      },
      initYears: vi.fn().mockResolvedValue([2026, 2025, 2024]),
      ensureSubject: vi.fn().mockResolvedValue([]),
      ensureYear: vi.fn().mockResolvedValue([])
    }

    const { useQuestionBankLoader } = await import('../../../src/composables/useQuestionBankLoader.js')
    const mounted = await mountComposable(() =>
      useQuestionBankLoader({
        questionBankStore: store,
        selectedYear,
        selectedExamCode,
        selectedSubject: ref('ds')
      })
    )

    expect(store.ensureYear).toHaveBeenCalledWith(2026, { examCode: '408' })

    store.ensureYear.mockClear()
    selectedYear.value = 2025
    await flushPromises()
    expect(store.ensureYear).toHaveBeenCalledWith(2025, { examCode: '408' })

    store.ensureYear.mockClear()
    await mounted.unmount()
    await vi.advanceTimersByTimeAsync(600)
    await flushPromises()

    expect(questionBankSyncState.unsubscribe).toHaveBeenCalledTimes(1)
    expect(store.ensureYear).not.toHaveBeenCalled()
  })
})
