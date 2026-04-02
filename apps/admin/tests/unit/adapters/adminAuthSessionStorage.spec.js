import {
  clearAdminAuthSession,
  readAdminAuthSession,
  subscribeAdminAuthSession,
  writeAdminAuthSession
} from '../../../src/adapters/adminAuthSessionStorage'

describe('adminAuthSessionStorage', () => {
  it('emits changes for write and clear operations', () => {
    const listener = vi.fn()
    const unsubscribe = subscribeAdminAuthSession(listener)

    writeAdminAuthSession({
      user: { id: 1, name: '管理员', account: 'admin', role: 'admin' },
      accessToken: 'admin-token'
    })
    clearAdminAuthSession()

    expect(listener).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({
        accessToken: 'admin-token'
      })
    )
    expect(listener).toHaveBeenNthCalledWith(2, null)

    unsubscribe()
  })

  it('clears malformed sessions instead of returning half-valid state', () => {
    sessionStorage.setItem('admin.auth.session.v1', '{bad-json')

    expect(readAdminAuthSession()).toBeNull()
    expect(sessionStorage.getItem('admin.auth.session.v1')).toBeNull()
  })
})
