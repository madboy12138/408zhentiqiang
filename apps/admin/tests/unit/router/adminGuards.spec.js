describe('adminGuards', () => {
  beforeEach(() => {
    sessionStorage.clear()
  })

  it('redirects protected admin routes to /login and stores the pending path', async () => {
    const guards = await import('../../../src/router/adminGuards.js')
    const redirect = await import('../../../src/router/adminAuthRedirect.js')

    const result = guards.handleAdminAuthGuard({
      fullPath: '/guides',
      meta: { requiresAdminAuth: true }
    })

    expect(result).toBe('/login')
    expect(redirect.getPendingAdminAuthRedirect()).toBe('/guides')
  })

  it('redirects invalid protected admin routes to /login without preserving a stale pending path', async () => {
    const guards = await import('../../../src/router/adminGuards.js')
    const redirect = await import('../../../src/router/adminAuthRedirect.js')
    redirect.setPendingAdminAuthRedirect('/authoring')

    const result = guards.handleAdminAuthGuard({
      fullPath: '/questions',
      meta: { requiresAdminAuth: true }
    })

    expect(result).toBe('/login')
    expect(redirect.getPendingAdminAuthRedirect()).toBe('')
  })

  it('allows protected admin routes when a stored admin session exists', async () => {
    const storage = await import('../../../src/adapters/adminAuthSessionStorage.js')
    storage.writeAdminAuthSession({
      user: { account: 'admin', role: 'admin' },
      accessToken: 'token'
    })

    const guards = await import('../../../src/router/adminGuards.js')
    const result = guards.handleAdminAuthGuard({
      fullPath: '/authoring',
      meta: { requiresAdminAuth: true }
    })

    expect(result).toBe(true)
  })

  it('redirects guest-only admin routes to /authoring when already authenticated', async () => {
    const storage = await import('../../../src/adapters/adminAuthSessionStorage.js')
    storage.writeAdminAuthSession({
      user: { account: 'admin', role: 'admin' },
      accessToken: 'token'
    })

    const guards = await import('../../../src/router/adminGuards.js')
    const result = guards.handleAdminAuthGuard({
      fullPath: '/login',
      meta: { guestOnlyAdmin: true }
    })

    expect(result).toBe('/authoring')
  })

  it('derives admin nav active mode from route name', async () => {
    const guards = await import('../../../src/router/adminGuards.js')

    expect(guards.resolveAdminNavMode({ name: 'admin-guides' })).toBe('guides')
    expect(guards.resolveAdminNavMode({ name: 'admin-authoring' })).toBe('authoring')
    expect(guards.resolveAdminNavMode({ name: 'admin-not-found' })).toBe('')
  })
})
