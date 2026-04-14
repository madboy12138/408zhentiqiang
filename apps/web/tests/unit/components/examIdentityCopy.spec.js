import { afterEach, describe, expect, it } from 'vitest'
import { createApp, nextTick } from 'vue'

async function mountComponent(Component, props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const app = createApp(Component, props)
  app.mount(container)
  await nextTick()
  return { app, container }
}

afterEach(() => {
  document.body.innerHTML = ''
})

describe('exam identity copy', () => {
  it('renders the top bar brand with the current exam title', async () => {
    const { default: AppTopBar } = await import('../../../src/components/AppTopBar.vue')
    const { app, container } = await mountComponent(AppTopBar, {
      examTitle: '396 经综'
    })

    const heading = container.querySelector('.brand-title')
    expect(heading?.textContent).toContain('396 经综')
    expect(heading?.textContent).toContain('真题墙')
    expect(heading?.getAttribute('aria-label')).toBe('396 经综真题墙')
    app.unmount()
  })

  it('renders login dialog subtitle with the current exam title', async () => {
    const { default: LoginDialog } = await import('../../../src/components/LoginDialog.vue')
    const { app, container } = await mountComponent(LoginDialog, {
      isOpen: true,
      mode: 'login',
      examTitle: '408 计科'
    })

    expect(container.textContent).toContain('登录你的 408 计科账号')
    app.unmount()
  })

  it('renders register dialog subtitle with the current exam title', async () => {
    const { default: LoginDialog } = await import('../../../src/components/LoginDialog.vue')
    const { app, container } = await mountComponent(LoginDialog, {
      isOpen: true,
      mode: 'register',
      examTitle: '396 经综'
    })

    expect(container.textContent).toContain('注册你的 396 经综账号')
    app.unmount()
  })
})
