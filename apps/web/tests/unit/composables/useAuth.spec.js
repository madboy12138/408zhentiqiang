const authRepositoryMock = vi.hoisted(() => ({
  deleteCurrentAccount: vi.fn(),
  loginWithPassword: vi.fn(),
  refreshAuthSession: vi.fn(),
  registerWithPassword: vi.fn(),
  requestPasswordResetCode: vi.fn(),
  resetPasswordWithCode: vi.fn(),
  updateUserProfile: vi.fn(),
  uploadUserAvatarImage: vi.fn()
}))

vi.mock('../../../src/repositories/authRepository.js', () => authRepositoryMock)

async function loadUseAuth() {
  vi.resetModules()
  return await import('../../../src/composables/useAuth.js')
}

describe('useAuth', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
    Object.values(authRepositoryMock).forEach((mockFn) => mockFn.mockReset())
  })

  it('keeps the aggregated login flow stable after splitting auth modules', async () => {
    authRepositoryMock.loginWithPassword.mockResolvedValue({
      accessToken: 'token-1',
      refreshToken: 'refresh-1',
      user: {
        id: 1,
        account: 'alice',
        name: 'Alice'
      }
    })

    const { useAuth } = await loadUseAuth()
    const auth = useAuth()

    auth.openLoginDialog()
    expect(auth.loginDialogOpen.value).toBe(true)

    await auth.submitAuth({
      account: 'alice',
      password: 'secret'
    })

    expect(authRepositoryMock.loginWithPassword).toHaveBeenCalledWith({
      account: 'alice',
      password: 'secret'
    })
    expect(auth.isLoggedIn.value).toBe(true)
    expect(auth.userName.value).toBe('Alice')
    expect(auth.userAccount.value).toBe('alice')
    expect(auth.loginDialogOpen.value).toBe(false)
  })

  it('keeps recovery and profile flows available through the same useAuth interface', async () => {
    authRepositoryMock.requestPasswordResetCode.mockResolvedValue({
      message: '验证码已发送',
      devCode: '123456'
    })
    authRepositoryMock.resetPasswordWithCode.mockResolvedValue({
      message: '密码重置成功'
    })
    authRepositoryMock.loginWithPassword.mockResolvedValue({
      accessToken: 'token-2',
      refreshToken: 'refresh-2',
      user: {
        id: 2,
        account: 'bob',
        name: 'Bob'
      }
    })
    authRepositoryMock.updateUserProfile.mockResolvedValue({
      message: '个人资料已更新',
      user: {
        id: 2,
        account: 'bob',
        name: 'Bobby',
        avatar: '/avatar.png'
      }
    })
    authRepositoryMock.deleteCurrentAccount.mockResolvedValue({
      message: '账号已注销'
    })

    const { useAuth } = await loadUseAuth()
    const auth = useAuth()

    auth.openForgotDialog()
    await auth.sendResetCode('bob')
    expect(auth.forgotDevCode.value).toBe('123456')

    await auth.submitResetPassword({
      account: 'bob',
      code: '123456',
      newPassword: 'new-secret'
    })
    expect(auth.loginDialogOpen.value).toBe(true)
    expect(auth.authDialogMode.value).toBe('login')

    await auth.submitAuth({
      account: 'bob',
      password: 'new-secret'
    })
    auth.openAvatarDialog()
    await auth.saveProfile({
      name: 'Bobby',
      avatar: '/avatar.png'
    })

    expect(auth.userName.value).toBe('Bobby')
    expect(auth.userAvatar.value).toBe('/avatar.png')

    await auth.deleteAccount('new-secret')
    expect(auth.isLoggedIn.value).toBe(false)
    expect(auth.avatarDialogOpen.value).toBe(false)
  })
})
