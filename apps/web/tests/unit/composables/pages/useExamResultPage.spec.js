import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, reactive, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: null
}))
const routerPushMock = vi.hoisted(() => vi.fn())
const routerReplaceMock = vi.hoisted(() => vi.fn())
const routerBackMock = vi.hoisted(() => vi.fn())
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
    push: routerPushMock,
    replace: routerReplaceMock,
    back: routerBackMock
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
    routerReplaceMock.mockReset()
    routerBackMock.mockReset()
    eventStreamState.connect.mockReset()
    eventStreamState.disconnect.mockReset()
    window.history.replaceState(null, '', '/')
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
        sections: [],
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

    mounted.exposed.startReview('all', 'q-12')
    expect(routerPushMock).toHaveBeenLastCalledWith({
      path: '/mock-exam/review/12',
      query: { scope: 'all', from: 'result', questionUid: 'q-12', year: '2024' }
    })

    window.history.replaceState({ back: '/mock-exam?year=2024' }, '', '/mock-exam/result/12?year=2024')
    mounted.exposed.goBackToMockExam()
    expect(routerBackMock).toHaveBeenCalledTimes(1)
    expect(routerReplaceMock).not.toHaveBeenCalled()

    mounted.unmount()
  })

  it('falls back to replace when returning from a directly opened result page', async () => {
    const { useExamResultPage } = await import('../../../../src/composables/pages/useExamResultPage.js')
    const mounted = await mountComposable(() => useExamResultPage(ref(12)))

    mounted.exposed.goBackToMockExam()
    expect(routerBackMock).not.toHaveBeenCalled()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2024' }
    })

    mounted.unmount()
  })

  it('does not expose attachment preview metadata on subjective archive cards', async () => {
    resultStoreState.current.result.value.subjectiveItems = [
      {
        questionUid: 'q-subjective',
        questionId: 41,
        year: 2024,
        sectionLabel: '操作系统',
        gradingStatus: 'graded',
        scoreAwarded: 10,
        score: 12,
        gradingSummary: '关键结论基本齐全',
        subjectiveAnswerAttachment: {
          url: 'http://test/image.png',
          filename: 'image.png'
        }
      }
    ]

    const { useExamResultPage } = await import('../../../../src/composables/pages/useExamResultPage.js')
    const mounted = await mountComposable(() => useExamResultPage(ref(12)))

    expect(mounted.exposed.subjectiveHeatmapCards.value).toHaveLength(1)
    expect(mounted.exposed.subjectiveHeatmapCards.value[0]).not.toHaveProperty('hasAttachment')
    expect(mounted.exposed.subjectiveHeatmapCards.value[0]).not.toHaveProperty('attachmentUrl')

    mounted.unmount()
  })

  it('hides the wrong-only review entry when no objective wrong items remain', async () => {
    resultStoreState.current.result.value.objectiveItems = [
      {
        questionUid: 'q-correct',
        questionId: 1,
        type: 'choice',
        selectedOption: 'A',
        correctAnswer: 'A'
      }
    ]

    const { useExamResultPage } = await import('../../../../src/composables/pages/useExamResultPage.js')
    const mounted = await mountComposable(() => useExamResultPage(ref(12)))

    expect(mounted.exposed.shouldShowSecondaryReviewEntry.value).toBe(false)

    mounted.unmount()
  })
})
