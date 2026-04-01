describe('adminGuards', () => {
  beforeEach(() => {
    sessionStorage.clear()
  })

  it('redirects protected admin routes to /admin/login and stores the pending path', async () => {
    const guards = await import('../../../src/router/adminGuards.js')
    const redirect = await import('../../../src/router/adminAuthRedirect.js')

    const result = guards.handleAdminAuthGuard({
      fullPath: '/admin/questions',
      meta: { requiresAdminAuth: true }
    })

    expect(result).toBe('/admin/login')
    expect(redirect.getPendingAdminAuthRedirect()).toBe('/admin/questions')
  })

  it('allows protected admin routes when a stored admin session exists', async () => {
    const storage = await import('../../../src/adapters/adminAuthSessionStorage.js')
    storage.writeAdminAuthSession({
      user: { account: 'admin', role: 'admin' },
      accessToken: 'token'
    })

    const guards = await import('../../../src/router/adminGuards.js')
    const result = guards.handleAdminAuthGuard({
      fullPath: '/admin/questions',
      meta: { requiresAdminAuth: true }
    })

    expect(result).toBe(true)
  })

  it('redirects guest-only admin routes to /admin/authoring when already authenticated', async () => {
    const storage = await import('../../../src/adapters/adminAuthSessionStorage.js')
    storage.writeAdminAuthSession({
      user: { account: 'admin', role: 'admin' },
      accessToken: 'token'
    })

    const guards = await import('../../../src/router/adminGuards.js')
    const result = guards.handleAdminAuthGuard({
      fullPath: '/admin/login',
      meta: { guestOnlyAdmin: true }
    })

    expect(result).toBe('/admin/authoring')
  })

  it('derives admin nav active mode from route name', async () => {
    const guards = await import('../../../src/router/adminGuards.js')

    expect(guards.resolveAdminNavMode({ name: 'admin-guides' })).toBe('guides')
    expect(guards.resolveAdminNavMode({ name: 'admin-questions' })).toBe('questions')
    expect(guards.resolveAdminNavMode({ name: 'admin-authoring' })).toBe('authoring')
  })
})
