import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick, reactive, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: null
}))
const routerBackMock = vi.hoisted(() => vi.fn())
const routerReplaceMock = vi.hoisted(() => vi.fn())
const sessionStoreState = vi.hoisted(() => ({
  current: null
}))

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    back: routerBackMock,
    replace: routerReplaceMock
  })
}))

vi.mock('../../../src/stores/useMockExamSessionStore.js', () => ({
  useMockExamSessionStore: () => sessionStoreState.current
}))

vi.mock('../../../src/components/exam/ExamShell.vue', () => ({
  default: defineComponent({
    emits: ['back'],
    setup(_, { emit }) {
      return () =>
        h('button', {
          class: 'exam-shell-back-stub',
          onClick: () => emit('back')
        }, '返回模考首页')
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

function createSessionStore(sessionRef) {
  return {
    loading: ref(false),
    errorText: ref(''),
    saveErrorText: ref(''),
    submitting: ref(false),
    abandoning: ref(false),
    session: sessionRef,
    items: ref([]),
    answersByUid: ref({}),
    currentIndex: ref(0),
    currentQuestion: ref(null),
    currentAnswer: ref(null),
    answeredCount: ref(0),
    markedCount: ref(0),
    remainingSeconds: ref(120),
    currentSaveMessage: ref('已自动保存'),
    currentSubjectiveImageState: ref({}),
    timedOutSubmissionTriggered: ref(false),
    submitSaveProgress: ref({}),
    loadSession: vi.fn(),
    selectQuestion: vi.fn(),
    goPrev: vi.fn(),
    goNext: vi.fn(),
    selectChoice: vi.fn(),
    updateSubjectiveAnswerMode: vi.fn(),
    updateSubjectiveAnswer: vi.fn(),
    uploadSubjectiveAnswerImage: vi.fn(),
    toggleMark: vi.fn(),
    submit: vi.fn(),
    abandon: vi.fn(),
    retryFailedSubmitSaves: vi.fn(),
    markTimedOutSubmissionTriggered: vi.fn()
  }
}

describe('ExamSessionView', () => {
  beforeEach(() => {
    routeState.current = reactive({
      query: { year: '2024' }
    })
    routerBackMock.mockReset()
    routerReplaceMock.mockReset()
    window.history.replaceState(null, '', '/')
  })

  afterEach(() => {
    document.body.innerHTML = ''
    vi.resetModules()
  })

  it('replaces the session route with result when the session ends', async () => {
    const sessionRef = ref({
      id: 12,
      year: 2024,
      status: 'in_progress'
    })
    sessionStoreState.current = createSessionStore(sessionRef)

    const { default: ExamSessionView } = await import('../../../src/views/ExamSessionView.vue')
    const mounted = await mountView(ExamSessionView, { sessionId: 12 })

    sessionRef.value = {
      ...sessionRef.value,
      status: 'submitted'
    }
    await mounted.flush()

    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam/result/12',
      query: { year: '2024' }
    })

    mounted.app.unmount()
  })

  it('uses browser back for the page return button when history has a back entry', async () => {
    const sessionRef = ref({
      id: 12,
      year: 2024,
      status: 'in_progress'
    })
    sessionStoreState.current = createSessionStore(sessionRef)
    window.history.replaceState({ back: '/mock-exam?year=2024' }, '', '/mock-exam/session/12?year=2024')

    const { default: ExamSessionView } = await import('../../../src/views/ExamSessionView.vue')
    const mounted = await mountView(ExamSessionView, { sessionId: 12 })

    mounted.container.querySelector('.exam-shell-back-stub')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await mounted.flush()

    expect(routerBackMock).toHaveBeenCalledTimes(1)
    expect(routerReplaceMock).not.toHaveBeenCalled()

    mounted.app.unmount()
  })

  it('falls back to replacing with landing when the session page is opened directly', async () => {
    const sessionRef = ref({
      id: 12,
      year: 2024,
      status: 'in_progress'
    })
    sessionStoreState.current = createSessionStore(sessionRef)

    const { default: ExamSessionView } = await import('../../../src/views/ExamSessionView.vue')
    const mounted = await mountView(ExamSessionView, { sessionId: 12 })

    mounted.container.querySelector('.exam-shell-back-stub')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await mounted.flush()

    expect(routerBackMock).not.toHaveBeenCalled()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2024' }
    })

    mounted.app.unmount()
  })

  it('replaces the session route with landing when the session is abandoned', async () => {
    const sessionRef = ref({
      id: 12,
      year: 2024,
      status: 'in_progress'
    })
    sessionStoreState.current = createSessionStore(sessionRef)

    const { default: ExamSessionView } = await import('../../../src/views/ExamSessionView.vue')
    const mounted = await mountView(ExamSessionView, { sessionId: 12 })

    sessionRef.value = {
      ...sessionRef.value,
      status: 'abandoned'
    }
    await mounted.flush()

    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2024' }
    })

    mounted.app.unmount()
  })

  it('writes the current question into the route query for refresh recovery', async () => {
    const sessionRef = ref({
      id: 12,
      year: 2024,
      status: 'in_progress'
    })
    const store = createSessionStore(sessionRef)
    store.items = ref([
      { questionUid: 'q-1' },
      { questionUid: 'q-2' }
    ])
    store.currentQuestion = ref({ questionUid: 'q-2' })
    sessionStoreState.current = store

    const { default: ExamSessionView } = await import('../../../src/views/ExamSessionView.vue')
    const mounted = await mountView(ExamSessionView, { sessionId: 12 })

    await mounted.flush()
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam/session/12',
      query: {
        questionUid: 'q-2',
        year: '2024'
      }
    })

    mounted.app.unmount()
  })

  it('restores the selected question from the route query after reload', async () => {
    const sessionRef = ref({
      id: 12,
      year: 2024,
      status: 'in_progress'
    })
    const store = createSessionStore(sessionRef)
    store.items = ref([
      { questionUid: 'q-1' },
      { questionUid: 'q-2' }
    ])
    store.currentQuestion = ref({ questionUid: 'q-1' })
    sessionStoreState.current = store
    routeState.current = reactive({
      query: {
        year: '2024',
        questionUid: 'q-2'
      }
    })

    const { default: ExamSessionView } = await import('../../../src/views/ExamSessionView.vue')
    const mounted = await mountView(ExamSessionView, { sessionId: 12 })

    await mounted.flush()
    expect(store.selectQuestion).toHaveBeenCalledWith('q-2')

    mounted.app.unmount()
  })
})
