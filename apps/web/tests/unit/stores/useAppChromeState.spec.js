import { nextTick, reactive } from 'vue'

const routeState = vi.hoisted(() => ({
  current: { name: 'mock-exam', path: '/mock-exam', fullPath: '/mock-exam', query: {}, meta: {} }
}))
const routerPushMock = vi.hoisted(() => vi.fn())
const routerReplaceMock = vi.hoisted(() => vi.fn())
const logoutMock = vi.hoisted(() => vi.fn())
const authStateRef = vi.hoisted(() => ({
  proxy: null
}))
const examStatsStoreMock = vi.hoisted(() => ({
  statsPayload: { value: null },
  loading: { value: false },
  load: vi.fn(),
  reset: vi.fn()
}))

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    push: routerPushMock,
    replace: routerReplaceMock
  })
}))

vi.mock('../../../src/composables/useAuth.js', async () => {
  const { computed, reactive } = await import('vue')
  authStateRef.proxy ||= reactive({
    isLoggedIn: false,
    avatarDialogOpen: false,
    userAccount: ''
  })
  return {
    useAuth: () => ({
      isLoggedIn: computed(() => authStateRef.proxy.isLoggedIn),
      avatarDialogOpen: computed(() => authStateRef.proxy.avatarDialogOpen),
      userAccount: computed(() => authStateRef.proxy.userAccount),
      logout: logoutMock
    })
  }
})

vi.mock('../../../src/stores/useExamStatsStore.js', () => ({
  useExamStatsStore: () => examStatsStoreMock
}))

async function loadModule() {
  vi.resetModules()
  return await import('../../../src/stores/useAppChromeState.js')
}

describe('useAppChromeState', () => {
  beforeEach(async () => {
    await import('../../../src/composables/useAuth.js')
    routeState.current = { name: 'mock-exam', path: '/mock-exam', fullPath: '/mock-exam', query: {}, meta: {} }
    authStateRef.proxy.isLoggedIn = false
    authStateRef.proxy.avatarDialogOpen = false
    authStateRef.proxy.userAccount = ''
    window.localStorage.clear()
    routerPushMock.mockReset()
    routerReplaceMock.mockReset()
    logoutMock.mockReset()
    examStatsStoreMock.load.mockReset()
    examStatsStoreMock.reset.mockReset()
  })

  it('keeps protected routes in place and exposes the login gate when auth is lost', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = {
      name: 'wrong-book',
      path: '/wrong-book',
      fullPath: '/wrong-book',
      query: {},
      meta: { requiresAuth: true }
    }

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()

    expect(chrome.requiresLoginGate.value).toBe(false)
    authStateRef.proxy.isLoggedIn = false
    await Promise.resolve()

    expect(examStatsStoreMock.reset).toHaveBeenCalled()
    expect(routerReplaceMock).not.toHaveBeenCalled()
    expect(chrome.requiresLoginGate.value).toBe(true)
  })

  it('does not navigate to stale protected paths after login', async () => {
    const { useAppChromeState } = await loadModule()
    useAppChromeState()

    authStateRef.proxy.isLoggedIn = true
    await Promise.resolve()

    expect(routerPushMock).not.toHaveBeenCalled()
  })

  it('preserves mock-exam year when returning to landing from a mock-exam sub route', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = {
      name: 'mock-exam-session',
      path: '/mock-exam/session/12',
      fullPath: '/mock-exam/session/12?year=2024',
      query: { year: '2024' },
      meta: { requiresAuth: true }
    }

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()

    await chrome.handleWorkspaceModeChange('mockExam')
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2024' }
    })
    expect(routerPushMock).not.toHaveBeenCalled()
  })

  it('does not inherit year from non mock-exam workspaces', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = {
      name: 'wrong-book',
      path: '/wrong-book',
      fullPath: '/wrong-book?year=2025',
      query: { year: '2025' },
      meta: {}
    }

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()

    await chrome.handleWorkspaceModeChange('mockExam')
    expect(routerPushMock).toHaveBeenCalledWith('/mock-exam')
  })

  it('restores the latest mock-exam target when returning from protected workspaces', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = reactive({
      name: 'mock-exam',
      path: '/mock-exam',
      fullPath: '/mock-exam?exam=408&year=2024',
      query: {
        exam: '408',
        year: '2024'
      },
      meta: {}
    })

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()
    await nextTick()

    routeState.current.name = 'mock-exam'
    routeState.current.path = '/mock-exam'
    routeState.current.fullPath = '/mock-exam'
    routeState.current.query = {}
    routeState.current.meta = { requiresAuth: true }
    await nextTick()

    await chrome.handleWorkspaceModeChange('mockExam')
    expect(routerPushMock).toHaveBeenLastCalledWith({
      path: '/mock-exam',
      query: {
        exam: '408',
        year: '2024'
      }
    })

    routerPushMock.mockClear()
    routeState.current.name = 'wrong-book'
    routeState.current.path = '/wrong-book'
    routeState.current.fullPath = '/wrong-book'
    routeState.current.query = {}
    await nextTick()

    await chrome.handleWorkspaceModeChange('mockExam')
    expect(routerPushMock).toHaveBeenLastCalledWith({
      path: '/mock-exam',
      query: {
        exam: '408',
        year: '2024'
      }
    })
  })

  it('restores the latest wrong-book filter when returning from another workspace', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = reactive({
      name: 'wrong-book',
      path: '/wrong-book',
      fullPath: '/wrong-book?exam=408&section=os',
      query: {
        exam: '408',
        section: 'os'
      },
      meta: { workspaceMode: 'wrongBook', examContext: 'weak' }
    })

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()
    await nextTick()

    routeState.current.name = 'mock-exam'
    routeState.current.path = '/mock-exam'
    routeState.current.fullPath = '/mock-exam?exam=408&year=2024'
    routeState.current.query = {
      exam: '408',
      year: '2024'
    }
    routeState.current.meta = { workspaceMode: 'mockExam', examContext: 'weak' }
    await nextTick()

    await chrome.handleWorkspaceModeChange('wrongBook')
    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/wrong-book',
      query: {
        exam: '408',
        section: 'os'
      }
    })
    expect(routerReplaceMock).not.toHaveBeenCalled()
  })

  it('uses replace when leaving a strong-context subpage through workspace navigation', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = reactive({
      name: 'mock-exam-review',
      path: '/mock-exam/review/12',
      fullPath: '/mock-exam/review/12?exam=408&year=2024&from=result',
      query: {
        exam: '408',
        year: '2024',
        from: 'result'
      },
      meta: { workspaceMode: 'mockExam', examContext: 'strong' }
    })

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()
    await nextTick()

    await chrome.handleWorkspaceModeChange('wrongBook')
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/wrong-book',
      query: {
        exam: '408'
      }
    })
    expect(routerPushMock).not.toHaveBeenCalled()
  })

  it('exposes the current exam identity from shared exam config', async () => {
    routeState.current = reactive({
      name: 'mock-exam',
      path: '/mock-exam',
      fullPath: '/mock-exam?exam=396',
      query: { exam: '396' },
      meta: {}
    })

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()

    expect(chrome.currentExamTitle.value).toBe('396 经综')
    expect(chrome.currentExamBrandTitle.value).toBe('396 经综真题墙')

    routeState.current.fullPath = '/mock-exam?exam=408'
    routeState.current.query = { exam: '408' }
    await nextTick()

    expect(chrome.currentExamTitle.value).toBe('408 计科')
    expect(chrome.currentExamBrandTitle.value).toBe('408 计科真题墙')
  })

  it('shows the current exam entry only on weak-context pages and records recent exams there', async () => {
    authStateRef.proxy.userAccount = 'tester'
    routeState.current = reactive({
      name: 'mock-exam',
      path: '/mock-exam',
      fullPath: '/mock-exam?exam=396',
      query: { exam: '396' },
      meta: { workspaceMode: 'mockExam', examContext: 'weak' }
    })

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()

    expect(chrome.showCurrentExamEntry.value).toBe(true)
    expect(JSON.parse(window.localStorage.getItem('exam.navigation-preferences.v1:tester'))).toEqual({
      favoriteExamCodes: [],
      recentExamCodes: ['396'],
      lastVisitedQuestion: null
    })

    routeState.current.name = 'mock-exam-result'
    routeState.current.path = '/mock-exam/result/12'
    routeState.current.fullPath = '/mock-exam/result/12?exam=396'
    routeState.current.meta = { workspaceMode: 'mockExam', examContext: 'strong' }
    await nextTick()

    expect(chrome.showCurrentExamEntry.value).toBe(false)
  })

  it('treats practice as its own top-level workspace and returns to mock-exam landing on topbar switch', async () => {
    authStateRef.proxy.userAccount = 'tester'
    routeState.current = reactive({
      name: 'practice',
      path: '/practice',
      fullPath: '/practice?exam=408&section=cn&mode=practice',
      query: {
        exam: '408',
        section: 'cn',
        mode: 'practice'
      },
      meta: { workspaceMode: 'specialPractice', examContext: 'weak' }
    })

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()

    expect(chrome.workspaceMode.value).toBe('specialPractice')
    expect(chrome.showCurrentExamEntry.value).toBe(true)
    expect(chrome.showSpecialPracticeTab.value).toBe(true)

    await chrome.handleWorkspaceModeChange('mockExam')

    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: {
        exam: '408'
      }
    })
  })

  it('restores the latest practice target when returning from another workspace', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = reactive({
      name: 'practice',
      path: '/practice',
      fullPath: '/practice?exam=408&section=cn&mode=practice',
      query: {
        exam: '408',
        section: 'cn',
        mode: 'practice'
      },
      meta: { workspaceMode: 'specialPractice', examContext: 'weak' }
    })

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()
    await nextTick()

    routeState.current.name = 'mock-exam'
    routeState.current.path = '/mock-exam'
    routeState.current.fullPath = '/mock-exam?exam=408'
    routeState.current.query = { exam: '408' }
    routeState.current.meta = { workspaceMode: 'mockExam', examContext: 'weak' }
    await nextTick()

    await chrome.handleWorkspaceModeChange('specialPractice')
    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/practice',
      query: {
        exam: '408',
        section: 'cn'
      }
    })
  })

  it('hides the specialPractice tab for exams without the feature flag', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = reactive({
      name: 'mock-exam',
      path: '/mock-exam',
      fullPath: '/mock-exam?exam=396',
      query: { exam: '396' },
      meta: { workspaceMode: 'mockExam', examContext: 'weak' }
    })

    const { useAppChromeState } = await loadModule()
    const chrome = useAppChromeState()

    expect(chrome.showSpecialPracticeTab.value).toBe(false)

    routeState.current.fullPath = '/mock-exam?exam=408'
    routeState.current.query = { exam: '408' }
    await nextTick()

    expect(chrome.showSpecialPracticeTab.value).toBe(true)
  })
})
