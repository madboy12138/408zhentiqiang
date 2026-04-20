import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick, reactive, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: null
}))
const routerBackMock = vi.hoisted(() => vi.fn())
const routerReplaceMock = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    back: routerBackMock,
    replace: routerReplaceMock
  })
}))

vi.mock('../../../src/composables/useMarkdownRuntime.js', () => ({
  useMarkdownRuntime: () => ({
    renderMarkdown: (value) => value,
    ensureMarkdownRuntime: vi.fn()
  })
}))

vi.mock('../../../src/composables/pages/useWrongBookPageData.js', () => ({
  useWrongBookPageData: () => ({
    practiceBridge: {
      questionKey: () => '',
      selectedOptionFor: () => '',
      subjectiveDraftFor: () => '',
      subjectiveAnswerFor: () => '',
      submissionMetaFor: () => null,
      analysisVisibleFor: () => false,
      setChoiceFor: vi.fn(),
      setSubjectiveDraftFor: vi.fn(),
      submitForQuestion: vi.fn(),
      toggleAnalysisFor: vi.fn()
    },
    wrongBookBridge: {
      toggleWrongByKey: vi.fn(),
      markWrongCollectionByKey: vi.fn()
    },
    wrongCollectedQuestions: ref([])
  })
}))

vi.mock('../../../src/components/review/ReviewWorkspaceShell.vue', () => ({
  default: defineComponent({
    setup(_, { slots }) {
      return () => h('section', { class: 'review-shell-stub' }, [
        h('div', { class: 'toolbar-slot' }, slots.toolbar ? slots.toolbar() : []),
        h('div', { class: 'empty-slot' }, slots.empty ? slots.empty() : [])
      ])
    }
  })
}))

async function mountView(ViewComponent, props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const app = createApp(ViewComponent, props)
  app.mount(container)
  await nextTick()

  return {
    app,
    container,
    async flush() {
      await nextTick()
    }
  }
}

describe('WrongBookReviewView', () => {
  beforeEach(() => {
    routeState.current = reactive({
      query: { exam: '408', section: 'os' }
    })
    routerBackMock.mockReset()
    routerReplaceMock.mockReset()
    window.history.replaceState(null, '', '/')
  })

  afterEach(() => {
    document.body.innerHTML = ''
    vi.resetModules()
  })

  it('uses browser back when returning from review to the wrong-book list', async () => {
    window.history.replaceState(
      { back: '/wrong-book?exam=408&section=os' },
      '',
      '/wrong-book/review?exam=408&section=os'
    )

    const { default: WrongBookReviewView } = await import('../../../src/views/WrongBookReviewView.vue')
    const mounted = await mountView(WrongBookReviewView)

    expect(mounted.container.textContent).toContain('返回错题中心')
    expect(mounted.container.textContent).toContain('错题中心 · 错题复盘')

    mounted.container.querySelector('.learning-back-button')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await mounted.flush()

    expect(routerBackMock).toHaveBeenCalledTimes(1)
    expect(routerReplaceMock).not.toHaveBeenCalled()

    mounted.app.unmount()
  })

  it('falls back to replacing with the current wrong-book list when opened directly', async () => {
    const { default: WrongBookReviewView } = await import('../../../src/views/WrongBookReviewView.vue')
    const mounted = await mountView(WrongBookReviewView)

    mounted.container.querySelector('.learning-back-button')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await mounted.flush()

    expect(routerBackMock).not.toHaveBeenCalled()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/wrong-book',
      query: {
        exam: '408',
        section: 'os'
      }
    })

    mounted.app.unmount()
  })
})
