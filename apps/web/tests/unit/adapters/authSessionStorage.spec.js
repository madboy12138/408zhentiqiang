import {
  clearAuthSession,
  readAuthSession,
  subscribeAuthSession,
  writeAuthSession
} from '../../../src/adapters/authSessionStorage'

describe('authSessionStorage', () => {
  it('emits changes for write and clear operations', () => {
    const listener = vi.fn()
    const unsubscribe = subscribeAuthSession(listener)

    writeAuthSession({
      user: { id: 1, name: '测试用户', account: 'tester' },
      accessToken: 'access-token',
      refreshToken: 'refresh-token'
    })
    clearAuthSession()

    expect(listener).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({
        accessToken: 'access-token',
        refreshToken: 'refresh-token'
      })
    )
    expect(listener).toHaveBeenNthCalledWith(2, null)

    unsubscribe()
  })

  it('clears malformed sessions instead of returning half-valid state', () => {
    sessionStorage.setItem('auth.session.v1', '{bad-json')

    expect(readAuthSession()).toBeNull()
    expect(sessionStorage.getItem('auth.session.v1')).toBeNull()
  })
})
