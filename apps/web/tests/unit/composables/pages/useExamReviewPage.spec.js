import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, reactive, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: null
}))
const routerPushMock = vi.hoisted(() => vi.fn())
const routerReplaceMock = vi.hoisted(() => vi.fn())
const routerBackMock = vi.hoisted(() => vi.fn())
const reviewStoreState = vi.hoisted(() => ({
  current: null
}))
const wrongBookState = vi.hoisted(() => ({
  canBatchAddToWrongBook: vi.fn(() => false),
  collectAddableObjectiveWrongItems: vi.fn(() => []),
  wrongBookBatchButtonLabel: vi.fn(() => '暂无客观错题可加入')
}))

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    push: routerPushMock,
    replace: routerReplaceMock,
    back: routerBackMock
  })
}))

vi.mock('../../../../src/composables/useExamReviewWrongBook.js', () => ({
  useExamReviewWrongBook: () => ({
    actionErrorText: ref(''),
    canBatchAddToWrongBook: wrongBookState.canBatchAddToWrongBook,
    collectAddableObjectiveWrongItems: wrongBookState.collectAddableObjectiveWrongItems,
    clearActionError: vi.fn(),
    isBatchAddingWrongBook: ref(false),
    isSavingWrongBook: vi.fn(() => false),
    isInWrongBook: vi.fn(() => false),
    wrongBookBatchButtonLabel: wrongBookState.wrongBookBatchButtonLabel,
    wrongBookButtonLabel: vi.fn(() => '加入错题中心'),
    syncWrongBookState: vi.fn(),
    addSingleToWrongBook: vi.fn(),
    addObjectiveWrongItemsToWrongBook: vi.fn()
  })
}))

vi.mock('../../../../src/composables/useMarkdownRuntime.js', () => ({
  useMarkdownRuntime: () => ({
    renderMarkdown: (value) => value,
    ensureMarkdownRuntime: vi.fn()
  })
}))

vi.mock('../../../../src/question-types/registry.js', () => ({
  buildReviewViewModel: () => ({ contentSections: [] }),
  getQuestionReviewComponent: () => 'SubjectiveReviewPanel',
  getQuestionTypeLabel: () => '主观题'
}))

vi.mock('../../../../src/stores/useExamReviewStore.js', () => ({
  useExamReviewStore: () => reviewStoreState.current
}))

vi.mock('../../../../src/stores/useWrongBookStore.js', () => ({
  useWrongBookStore: () => ({})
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

async function flushAsyncWork() {
  await Promise.resolve()
  await Promise.resolve()
  await nextTick()
}

describe('useExamReviewPage', () => {
  beforeEach(() => {
    routerPushMock.mockReset()
    routerReplaceMock.mockReset()
    routerBackMock.mockReset()
    wrongBookState.canBatchAddToWrongBook.mockReset()
    wrongBookState.canBatchAddToWrongBook.mockReturnValue(false)
    wrongBookState.collectAddableObjectiveWrongItems.mockReset()
    wrongBookState.collectAddableObjectiveWrongItems.mockReturnValue([])
    wrongBookState.wrongBookBatchButtonLabel.mockReset()
    wrongBookState.wrongBookBatchButtonLabel.mockReturnValue('暂无客观错题可加入')
    window.history.replaceState(null, '', '/')
    reviewStoreState.current = {
      loading: ref(false),
      errorText: ref(''),
      reviewPayload: ref(null),
      summary: ref({}),
      reviewItems: ref([]),
      selectedItem: ref(null),
      load: vi.fn().mockResolvedValue(null),
      selectItem: vi.fn(),
      reset: vi.fn()
    }
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('returns to result with year preserved when opened from result', async () => {
    routeState.current = reactive({
      query: { from: 'result', year: '2024' }
    })

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    window.history.replaceState({ back: '/mock-exam/result/12?year=2024' }, '', '/mock-exam/review/12?scope=all&from=result&year=2024')
    mounted.exposed.handleBack()
    expect(routerBackMock).toHaveBeenCalledTimes(1)
    expect(routerReplaceMock).not.toHaveBeenCalled()

    mounted.unmount()
  })

  it('uses the result fallback when the review page is opened directly', async () => {
    routeState.current = reactive({
      query: { from: 'result', year: '2024' }
    })

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    mounted.exposed.handleBack()
    expect(routerBackMock).not.toHaveBeenCalled()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam/result/12',
      query: { year: '2024' }
    })

    mounted.unmount()
  })

  it('uses the real session year for result fallback when the route query year is missing', async () => {
    routeState.current = reactive({
      query: { from: 'result' }
    })
    reviewStoreState.current.reviewPayload.value = {
      session: { year: 2024 }
    }

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    mounted.exposed.handleBack()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam/result/12',
      query: { year: '2024' }
    })

    mounted.unmount()
  })

  it('returns to landing with year preserved when opened from landing', async () => {
    routeState.current = reactive({
      query: { from: 'landing', year: '2025' }
    })

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 18, scope: 'reviewable' }, vi.fn()))

    mounted.exposed.handleBack()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2025' }
    })

    mounted.unmount()
  })

  it('selects the route question after review data loads', async () => {
    routeState.current = reactive({
      query: { from: 'result', year: '2024', questionUid: 'target-question' }
    })
    reviewStoreState.current.load = vi.fn().mockResolvedValue({
      items: [
        { questionUid: 'other-question' },
        { questionUid: 'target-question' }
      ]
    })

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    await flushAsyncWork()
    expect(reviewStoreState.current.selectItem).toHaveBeenCalledWith('target-question')

    mounted.unmount()
  })

  it('falls back to the first review item and repairs the route when the route question is absent', async () => {
    routeState.current = reactive({
      query: { from: 'result', year: '2024', questionUid: 'missing-question' }
    })
    reviewStoreState.current.load = vi.fn().mockResolvedValue({
      items: [{ questionUid: 'other-question' }]
    })

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    await flushAsyncWork()
    expect(reviewStoreState.current.selectItem).toHaveBeenCalledWith('other-question')
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam/review/12',
      query: {
        scope: 'all',
        from: 'result',
        questionUid: 'other-question',
        year: '2024'
      }
    })

    mounted.unmount()
  })

  it('syncs the route question after the user manually selects another item', async () => {
    routeState.current = reactive({
      query: { from: 'result', year: '2024', questionUid: 'target-question' }
    })
    reviewStoreState.current.load = vi.fn().mockResolvedValue({
      items: [
        { questionUid: 'target-question' },
        { questionUid: 'manual-question' }
      ]
    })

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    await flushAsyncWork()
    expect(reviewStoreState.current.selectItem).toHaveBeenCalledWith('target-question')

    reviewStoreState.current.selectItem.mockClear()
    routerReplaceMock.mockClear()
    mounted.exposed.handleSelectItem('manual-question')
    expect(reviewStoreState.current.selectItem).toHaveBeenCalledWith('manual-question')
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam/review/12',
      query: {
        scope: 'all',
        from: 'result',
        questionUid: 'manual-question',
        year: '2024'
      }
    })

    mounted.unmount()
  })

  it('writes the currently selected review item into the route when the page is opened without questionUid', async () => {
    routeState.current = reactive({
      query: { from: 'landing', year: '2024' }
    })
    reviewStoreState.current.reviewItems = ref([{ questionUid: 'first-question' }])
    reviewStoreState.current.selectedItem = ref({ questionUid: 'first-question' })
    reviewStoreState.current.load = vi.fn().mockResolvedValue({
      items: [{ questionUid: 'first-question' }]
    })

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'reviewable' }, vi.fn()))

    await flushAsyncWork()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam/review/12',
      query: {
        scope: 'reviewable',
        from: 'landing',
        questionUid: 'first-question',
        year: '2024'
      }
    })

    mounted.unmount()
  })

  it('collapses the review rail when only one review item remains', async () => {
    routeState.current = reactive({
      query: { from: 'result', year: '2024' }
    })
    reviewStoreState.current.reviewItems = ref([{ questionUid: 'only-question' }])

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    expect(mounted.exposed.shouldCollapseReviewRail.value).toBe(true)
    expect(mounted.exposed.shouldShowBatchWrongBookAction.value).toBe(false)

    mounted.unmount()
  })

  it('keeps collection actions visible when multiple objective wrong items can be batch-added', async () => {
    routeState.current = reactive({
      query: { from: 'result', year: '2024' }
    })
    reviewStoreState.current.reviewItems = ref([
      { questionUid: 'question-1', type: 'choice' },
      { questionUid: 'question-2', type: 'choice' }
    ])
    wrongBookState.collectAddableObjectiveWrongItems.mockReturnValue([
      { questionUid: 'question-1' },
      { questionUid: 'question-2' }
    ])

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    expect(mounted.exposed.shouldCollapseReviewRail.value).toBe(false)
    expect(mounted.exposed.shouldShowBatchWrongBookAction.value).toBe(true)

    mounted.unmount()
  })
})
