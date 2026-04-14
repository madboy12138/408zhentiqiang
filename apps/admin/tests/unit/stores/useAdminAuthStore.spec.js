const routerReplaceMock = vi.hoisted(() => vi.fn())
const routerCurrentRouteState = vi.hoisted(() => ({
  value: { path: '/login', meta: {} }
}))
const fetchCurrentAdminProfileMock = vi.hoisted(() => vi.fn())
const loginAdminWithPasswordMock = vi.hoisted(() => vi.fn())

vi.mock('../../../src/router/index.js', () => ({
  router: {
    replace: routerReplaceMock,
    currentRoute: routerCurrentRouteState
  }
}))

vi.mock('../../../src/repositories/adminAuthRepository.js', () => ({
  fetchCurrentAdminProfile: fetchCurrentAdminProfileMock,
  loginAdminWithPassword: loginAdminWithPasswordMock
}))

async function loadStoreModule() {
  vi.resetModules()
  return await import('../../../src/stores/admin/useAdminAuthStore.js')
}

describe('useAdminAuthStore', () => {
  beforeEach(async () => {
    sessionStorage.clear()
    routerReplaceMock.mockReset()
    fetchCurrentAdminProfileMock.mockReset()
    loginAdminWithPasswordMock.mockReset()
    routerCurrentRouteState.value = { path: '/login', meta: {} }

    const redirect = await import('../../../src/router/adminAuthRedirect.js')
    redirect.clearPendingAdminAuthRedirect()
  })

  it('restores a valid admin session and refreshes the stored user snapshot', async () => {
    const storage = await import('../../../src/adapters/adminAuthSessionStorage.js')
    storage.writeAdminAuthSession({
      user: { account: 'admin', role: 'admin', name: '旧管理员' },
      accessToken: 'token-1'
    })

    fetchCurrentAdminProfileMock.mockResolvedValue({
      account: 'admin',
      role: 'admin',
      name: '新管理员'
    })

    const { useAdminAuthStore } = await loadStoreModule()
    const store = useAdminAuthStore()
    const restored = await store.restoreSession()

    expect(restored).toBe(true)
    expect(store.isLoggedIn.value).toBe(true)
    expect(store.adminUser.value?.name).toBe('新管理员')
  })

  it('logs in and redirects to the pending admin path', async () => {
    loginAdminWithPasswordMock.mockResolvedValue({
      user: { account: 'admin', role: 'admin', name: '题库管理员' },
      accessToken: 'token-2'
    })

    const { useAdminAuthStore } = await loadStoreModule()
    const redirect = await import('../../../src/router/adminAuthRedirect.js')
    redirect.setPendingAdminAuthRedirect('/authoring')
    const store = useAdminAuthStore()
    const success = await store.submitLogin({
      account: 'admin',
      password: 'admin123456'
    })

    expect(success).toBe(true)
    expect(store.isLoggedIn.value).toBe(true)
    expect(routerReplaceMock).toHaveBeenCalledWith('/authoring')
  })

  it('falls back to /authoring when the pending admin path is stale', async () => {
    loginAdminWithPasswordMock.mockResolvedValue({
      user: { account: 'admin', role: 'admin', name: '题库管理员' },
      accessToken: 'token-stale'
    })

    const { useAdminAuthStore } = await loadStoreModule()
    const redirect = await import('../../../src/router/adminAuthRedirect.js')
    redirect.setPendingAdminAuthRedirect('/questions')
    const store = useAdminAuthStore()
    const success = await store.submitLogin({
      account: 'admin',
      password: 'admin123456'
    })

    expect(success).toBe(true)
    expect(routerReplaceMock).toHaveBeenCalledWith('/authoring')
  })

  it('clears session and redirects to /login when auth expires', async () => {
    loginAdminWithPasswordMock.mockResolvedValue({
      user: { account: 'admin', role: 'admin', name: '题库管理员' },
      accessToken: 'token-3'
    })

    const { useAdminAuthStore } = await loadStoreModule()
    const store = useAdminAuthStore()
    await store.submitLogin({
      account: 'admin',
      password: 'admin123456'
    })

    routerReplaceMock.mockReset()
    routerCurrentRouteState.value = { path: '/authoring', meta: { requiresAdminAuth: true } }

    await store.handleAuthExpired('登录已过期，请重新进入管理台')

    expect(store.isLoggedIn.value).toBe(false)
    expect(store.loginError.value).toBe('登录已过期，请重新进入管理台')
    expect(routerReplaceMock).toHaveBeenCalledWith('/login')
  })
})
