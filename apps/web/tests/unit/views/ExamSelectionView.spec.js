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
    authStateRef.state.userAvatar = ''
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

  it('renders the welcome headline, exam cards, section pills, and meta', async () => {
    const { app, container } = await mountView()

    expect(container.textContent).toContain('选择你的专属备考阵地')
    expect(container.textContent).toContain('选择后，我们将为你生成独立的知识图谱与刷题环境。全程沉浸，互不干扰。')
    expect(container.textContent).toContain('408 计科')
    expect(container.textContent).toContain('396 经综')
    expect(container.textContent).toContain('333 教综')
    expect(container.textContent).toContain('199 管综')
    expect(container.textContent).toContain('数据结构')
    expect(container.textContent).toContain('逻辑推理')
    expect(container.textContent).toContain('教育学原理')
    expect(container.textContent).toContain('150 分')
    expect(container.textContent).toContain('200 分')
    expect(container.textContent).toContain('180 分钟')

    const cards = container.querySelectorAll('.exam-card')
    expect(cards).toHaveLength(4)
    app.unmount()
  })

  it('opens the login dialog from the welcome header', async () => {
    const { app, container } = await mountView()

    const loginButton = container.querySelector('.auth-button-secondary')
    expect(loginButton).toBeTruthy()

    loginButton.click()
    expect(authMocks.openLoginDialog).toHaveBeenCalledTimes(1)
    app.unmount()
  })

  it('opens the register dialog from the welcome header primary cta', async () => {
    const { app, container } = await mountView()

    const registerButton = container.querySelector('.auth-button-primary')
    expect(registerButton).toBeTruthy()
    expect(registerButton.textContent).toContain('免费注册')

    registerButton.click()
    expect(authMocks.openRegisterDialog).toHaveBeenCalledTimes(1)
    app.unmount()
  })

  it('selects an exam and redirects to the default mock-exam workspace', async () => {
    vi.useFakeTimers()
    const { app, container } = await mountView()

    const targetCard = Array.from(container.querySelectorAll('.exam-card')).find((card) =>
      card.textContent?.includes('199 管综')
    )
    expect(targetCard).toBeTruthy()

    targetCard.click()
    await vi.advanceTimersByTimeAsync(121)

    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { exam: '199' }
    })
    app.unmount()
  })

  it('preserves the redirect target when entering from a guarded route', async () => {
    vi.useFakeTimers()
    routeState.query = {
      redirect: '/wrong-book'
    }

    const { app, container } = await mountView()
    const targetCard = Array.from(container.querySelectorAll('.exam-card')).find((card) =>
      card.textContent?.includes('396 经综')
    )
    expect(targetCard).toBeTruthy()

    targetCard.click()
    await vi.advanceTimersByTimeAsync(121)

    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/wrong-book',
      query: { exam: '396' }
    })
    app.unmount()
  })
})
