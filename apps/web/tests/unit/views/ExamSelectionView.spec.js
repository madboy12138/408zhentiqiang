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

function findTab(container, label) {
  return Array.from(container.querySelectorAll('.category-tab')).find((button) => button.textContent?.includes(label))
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

  it('defaults to the major tab when the user has no favorites', async () => {
    const { app, container } = await mountView()
    const activeTab = container.querySelector('.category-tab.is-active')

    expect(container.textContent).toContain('选择考试科目')
    expect(container.textContent).toContain('可按分类查找，也可收藏常用科目。')
    expect(container.textContent).toContain('我的科目')
    expect(container.textContent).toContain('专业课')
    expect(container.textContent).toContain('公共课')
    expect(activeTab?.textContent).toContain('专业课')
    expect(container.querySelectorAll('.exam-card')).toHaveLength(4)
    expect(container.textContent).toContain('408 计科')
    expect(container.textContent).toContain('396 经综')
    expect(container.textContent).toContain('333 教综')
    expect(container.textContent).toContain('199 管综')
    expect(container.textContent).not.toContain('150 分')
    expect(container.textContent).not.toContain('180 分钟')
    app.unmount()
  })

  it('ignores guest favorites and keeps the favorite tab empty before login', async () => {
    window.localStorage.setItem(
      'exam.navigation-preferences.v1:guest',
      JSON.stringify({
        favoriteExamCodes: ['408'],
        recentExamCodes: ['396']
      })
    )

    const { app, container } = await mountView()
    const favoriteTab = findTab(container, '我的科目')

    expect(container.querySelector('.category-tab.is-active')?.textContent).toContain('专业课')

    favoriteTab.click()
    await nextTick()

    expect(container.textContent).toContain('登录后可收藏科目')
    expect(container.textContent).toContain('登录后可将常用科目加入“我的科目”。')
    expect(container.querySelectorAll('.exam-card')).toHaveLength(0)
    app.unmount()
  })

  it('shows the favorite empty state and lets the user switch to business tabs', async () => {
    const { app, container } = await mountView()
    const favoriteTab = findTab(container, '我的科目')
    const majorAction = () => Array.from(container.querySelectorAll('.empty-action-button')).find((button) =>
      button.textContent?.includes('专业课')
    )
    const publicAction = () => Array.from(container.querySelectorAll('.empty-action-button')).find((button) =>
      button.textContent?.includes('公共课')
    )

    expect(favoriteTab).toBeTruthy()

    favoriteTab.click()
    await nextTick()

    expect(container.textContent).toContain('登录后可收藏科目')
    expect(container.textContent).toContain('登录后可将常用科目加入“我的科目”。')
    expect(majorAction()).toBeTruthy()
    expect(publicAction()).toBeTruthy()

    publicAction()?.click()
    await nextTick()

    expect(container.querySelector('.category-tab.is-active')?.textContent).toContain('公共课')
    expect(container.querySelectorAll('.exam-card')).toHaveLength(3)
    expect(container.textContent).toContain('301 数一')
    expect(container.textContent).toContain('302 数二')
    expect(container.textContent).toContain('303 数三')

    favoriteTab.click()
    await nextTick()

    majorAction()?.click()
    await nextTick()

    expect(container.querySelector('.category-tab.is-active')?.textContent).toContain('专业课')
    expect(container.querySelectorAll('.exam-card')).toHaveLength(4)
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
    expect(container.textContent).toContain('已定位')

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

  it('defaults to the favorite tab when navigation preferences already exist', async () => {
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

    expect(container.querySelector('.category-tab.is-active')?.textContent).toContain('我的科目')
    expect(container.textContent).toContain('408 计科')
    expect(container.querySelectorAll('.exam-card')).toHaveLength(1)
    expect(routerReplaceMock).not.toHaveBeenCalled()
    app.unmount()
  })

  it('lets the user cancel a favorite from the favorite tab', async () => {
    authStateRef.state.isLoggedIn = true
    authStateRef.state.userAccount = 'tester'
    authStateRef.state.userName = 'Tester'
    window.localStorage.setItem(
      'exam.navigation-preferences.v1:tester',
      JSON.stringify({
        favoriteExamCodes: ['408'],
        recentExamCodes: []
      })
    )

    const { app, container } = await mountView()
    const favoriteButton = container.querySelector('.favorite-toggle')

    expect(favoriteButton?.textContent).toContain('取消收藏')

    favoriteButton.click()
    await nextTick()

    expect(container.querySelectorAll('.exam-card')).toHaveLength(0)
    expect(container.textContent).toContain('暂无常用科目')
    expect(window.localStorage.getItem('exam.navigation-preferences.v1:tester')).toBeNull()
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

  it('requires login before favoriting an exam', async () => {
    const { app, container } = await mountView()
    const favoriteButton = container.querySelector('.favorite-toggle')

    expect(favoriteButton?.textContent).toContain('登录后收藏')

    favoriteButton.click()
    await nextTick()

    expect(authMocks.openLoginDialog).toHaveBeenCalledTimes(1)
    expect(window.localStorage.getItem('exam.navigation-preferences.v1:guest')).toBeNull()
    app.unmount()
  })
})
