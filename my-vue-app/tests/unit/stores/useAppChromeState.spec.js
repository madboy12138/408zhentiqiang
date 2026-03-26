const routeState = vi.hoisted(() => ({
  current: { name: 'practice', path: '/practice', fullPath: '/practice', meta: {} }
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
    avatarDialogOpen: false
  })
  return {
    useAuth: () => ({
      isLoggedIn: computed(() => authStateRef.proxy.isLoggedIn),
      avatarDialogOpen: computed(() => authStateRef.proxy.avatarDialogOpen),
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
    routeState.current = { name: 'practice', path: '/practice', fullPath: '/practice', meta: {} }
    authStateRef.proxy.isLoggedIn = false
    authStateRef.proxy.avatarDialogOpen = false
    routerPushMock.mockReset()
    routerReplaceMock.mockReset()
    logoutMock.mockReset()
    examStatsStoreMock.load.mockReset()
    examStatsStoreMock.reset.mockReset()
    const authRedirect = await import('../../../src/router/authRedirect.js')
    authRedirect.clearPendingAuthRedirect()
  })

  it('redirects to practice when auth is lost on a protected route', async () => {
    authStateRef.proxy.isLoggedIn = true
    routeState.current = {
      name: 'wrong-book',
      path: '/wrong-book',
      fullPath: '/wrong-book',
      meta: { requiresAuth: true }
    }

    const { useAppChromeState } = await loadModule()
    useAppChromeState()

    authStateRef.proxy.isLoggedIn = false
    await Promise.resolve()

    expect(examStatsStoreMock.reset).toHaveBeenCalled()
    expect(routerReplaceMock).toHaveBeenCalledWith('/practice')
  })

  it('consumes the pending redirect after login and clears it on logout', async () => {
    const authRedirect = await import('../../../src/router/authRedirect.js')
    authRedirect.setPendingAuthRedirect('/mock-exam/session/12')

    const { useAppChromeState } = await loadModule()
    useAppChromeState()

    authStateRef.proxy.isLoggedIn = true
    await Promise.resolve()

    expect(routerPushMock).toHaveBeenCalledWith('/mock-exam/session/12')
    expect(authRedirect.getPendingAuthRedirect()).toBe('')

    authRedirect.setPendingAuthRedirect('/wrong-book')
    authStateRef.proxy.isLoggedIn = false
    await Promise.resolve()

    expect(authRedirect.getPendingAuthRedirect()).toBe('')
  })
})
