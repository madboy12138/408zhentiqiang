import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, reactive, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: null
}))
const routerPushMock = vi.hoisted(() => vi.fn())
const resultStoreState = vi.hoisted(() => ({
  current: null
}))
const eventStreamState = vi.hoisted(() => ({
  connect: vi.fn(),
  disconnect: vi.fn()
}))

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    push: routerPushMock
  })
}))

vi.mock('../../../../src/stores/useExamResultStore.js', () => ({
  useExamResultStore: () => resultStoreState.current
}))

vi.mock('../../../../src/composables/useExamEventStream.js', () => ({
  useExamEventStream: () => eventStreamState
}))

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
  await Promise.resolve()
  await nextTick()
  return {
    exposed,
    unmount() {
      app.unmount()
      el.remove()
    }
  }
}

describe('useExamResultPage', () => {
  beforeEach(() => {
    routeState.current = reactive({
      query: { year: '2024' }
    })
    routerPushMock.mockReset()
    eventStreamState.connect.mockReset()
    eventStreamState.disconnect.mockReset()
    resultStoreState.current = {
      loading: ref(false),
      errorText: ref(''),
      result: ref({
        session: {
          id: 12,
          year: 2024,
          objectiveScore: 30,
          objectiveTotalScore: 40,
          usedMinutes: 100,
          finalScoreReady: true,
          finalTotalScore: 55,
          finalTotalPossible: 80
        },
        summary: {},
        subjects: [],
        objectiveItems: [],
        wrongItems: [],
        subjectiveItems: []
      }),
      load: vi.fn().mockResolvedValue(null)
    }
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('preserves year when moving between result, review, and landing', async () => {
    const { useExamResultPage } = await import('../../../../src/composables/pages/useExamResultPage.js')
    const mounted = await mountComposable(() => useExamResultPage(ref(12)))

    mounted.exposed.startReview('all')
    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/mock-exam/review/12',
      query: { scope: 'all', from: 'result', year: '2024' }
    })

    mounted.exposed.goBackToMockExam()
    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2024' }
    })

    mounted.unmount()
  })
})
