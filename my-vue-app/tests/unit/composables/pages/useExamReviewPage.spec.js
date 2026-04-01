import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, reactive, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: null
}))
const routerPushMock = vi.hoisted(() => vi.fn())
const reviewStoreState = vi.hoisted(() => ({
  current: null
}))

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    push: routerPushMock
  })
}))

vi.mock('../../../../src/composables/useExamReviewWrongBook.js', () => ({
  useExamReviewWrongBook: () => ({
    actionErrorText: ref(''),
    clearActionError: vi.fn(),
    isSavingWrongBook: vi.fn(() => false),
    isInWrongBook: vi.fn(() => false),
    wrongBookButtonLabel: vi.fn(() => '加入错题本'),
    syncWrongBookState: vi.fn(),
    addSingleToWrongBook: vi.fn()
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

describe('useExamReviewPage', () => {
  beforeEach(() => {
    routerPushMock.mockReset()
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

    mounted.exposed.handleBack()
    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/mock-exam/result/12',
      query: { year: '2024' }
    })

    mounted.unmount()
  })

  it('uses the real session year for back navigation when the route query year is missing', async () => {
    routeState.current = reactive({
      query: { from: 'result' }
    })
    reviewStoreState.current.reviewPayload.value = {
      session: { year: 2024 }
    }

    const { useExamReviewPage } = await import('../../../../src/composables/pages/useExamReviewPage.js')
    const mounted = await mountComposable(() => useExamReviewPage({ sessionId: 12, scope: 'all' }, vi.fn()))

    mounted.exposed.handleBack()
    expect(routerPushMock).toHaveBeenCalledWith({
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
    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2025' }
    })

    mounted.unmount()
  })
})
