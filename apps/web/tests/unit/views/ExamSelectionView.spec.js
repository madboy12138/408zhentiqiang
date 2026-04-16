import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick } from 'vue'

const routeState = vi.hoisted(() => ({
  query: {}
}))
const routerReplaceMock = vi.hoisted(() => vi.fn())
const authStateRef = vi.hoisted(() => ({
  state: null,
  refs: null
}))
const authMocks = vi.hoisted(() => ({
  openLoginDialog: vi.fn(),
  openRegisterDialog: vi.fn(),
  openAvatarDialog: vi.fn(),
  logout: vi.fn()
}))

vi.mock('vue-router', () => ({
  useRoute: () => routeState,
  useRouter: () => ({
    replace: routerReplaceMock
  })
}))

vi.mock('../../../src/composables/useAuth', async () => {
  const { reactive, toRefs } = await import('vue')
  authStateRef.state ||= reactive({
    isLoggedIn: false,
    userName: '',
    userAccount: '',
    userAvatar: ''
  })
  authStateRef.refs ||= toRefs(authStateRef.state)

  return {
    useAuth: () => ({
      ...authStateRef.refs,
      ...authMocks
    })
  }
})

async function mountView() {
  const { default: ExamSelectionView } = await import('../../../src/views/ExamSelectionView.vue')
  const container = document.createElement('div')
  document.body.appendChild(container)
  const app = createApp(ExamSelectionView)
  app.mount(container)
  await nextTick()
  return { app, container }
}

describe('ExamSelectionView', () => {
  beforeEach(async () => {
    await import('../../../src/composables/useAuth')
    routeState.query = {}
    authStateRef.state.isLoggedIn = false
    authStateRef.state.userName = ''
    authStateRef.state.userAccount = ''
    authStateRef.state.userAvatar = ''
    window.localStorage.clear()
    authMocks.openLoginDialog.mockReset()
    authMocks.openRegisterDialog.mockReset()
    authMocks.openAvatarDialog.mockReset()
    authMocks.logout.mockReset()
    routerReplaceMock.mockReset()
    vi.useRealTimers()
  })

  afterEach(() => {
    document.body.innerHTML = ''
    vi.useRealTimers()
  })

  it('renders the fixed major/public first layer and major exam cards by default', async () => {
    const { app, container } = await mountView()

    expect(container.textContent).toContain('先选分类，再进入考试')
    expect(container.textContent).toContain('业务上下文始终只有 exam')
    expect(container.textContent).toContain('专业课')
    expect(container.textContent).toContain('公共课')
    expect(container.querySelectorAll('.exam-card')).toHaveLength(4)
    expect(container.textContent).toContain('408 计科')
    expect(container.textContent).toContain('396 经综')
    expect(container.textContent).toContain('333 教综')
    expect(container.textContent).toContain('199 管综')
    app.unmount()
  })

  it('keeps the public tab framework even when no public exam exists yet', async () => {
    const { app, container } = await mountView()

    const publicTab = Array.from(container.querySelectorAll('.category-tab')).find((button) =>
      button.textContent?.includes('公共课')
    )
    expect(publicTab).toBeTruthy()

    publicTab.click()
    await nextTick()

    expect(container.querySelectorAll('.exam-card')).toHaveLength(0)
    expect(container.textContent).toContain('当前分类暂无考试')
    app.unmount()
  })

  it('searches across categories and only locates the exam before the user enters it', async () => {
    vi.useFakeTimers()
    routeState.query = {
      redirect: '/wrong-book/review?section=logic&questionUid=q-1'
    }

    const { app, container } = await mountView()
    const input = container.querySelector('input[type="search"]')
    expect(input).toBeTruthy()

    input.value = '管理'
    input.dispatchEvent(new Event('input'))
    await nextTick()

    const searchResult = container.querySelector('.search-result-item')
    expect(searchResult?.textContent).toContain('199 管综')

    searchResult.click()
    await nextTick()

    expect(routerReplaceMock).not.toHaveBeenCalled()
    expect(container.textContent).toContain('搜索已定位')

    const enterButton = Array.from(container.querySelectorAll('.enter-exam-button')).find((button) =>
      button.closest('.exam-card')?.textContent?.includes('199 管综')
    )
    expect(enterButton).toBeTruthy()

    enterButton.click()
    await vi.advanceTimersByTimeAsync(121)

    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/wrong-book',
      query: {
        exam: '199',
        section: 'logic'
      }
    })
    app.unmount()
  })

  it('shows favorites and recent groups from navigation preferences without changing the current exam', async () => {
    authStateRef.state.isLoggedIn = true
    authStateRef.state.userAccount = 'tester'
    authStateRef.state.userName = 'Tester'
    window.localStorage.setItem(
      'exam.navigation-preferences.v1:tester',
      JSON.stringify({
        favoriteExamCodes: ['408'],
        recentExamCodes: ['396', '333']
      })
    )

    const { app, container } = await mountView()

    expect(container.textContent).toContain('我的科目')
    expect(container.textContent).toContain('最近学习')
    expect(container.textContent).toContain('408 计科')
    expect(container.textContent).toContain('396 经综')
    expect(container.textContent).toContain('333 教综')
    expect(routerReplaceMock).not.toHaveBeenCalled()
    app.unmount()
  })

  it('opens the login dialog from the header', async () => {
    const { app, container } = await mountView()

    const loginButton = container.querySelector('.auth-button-secondary')
    expect(loginButton).toBeTruthy()

    loginButton.click()
    expect(authMocks.openLoginDialog).toHaveBeenCalledTimes(1)
    app.unmount()
  })
})
