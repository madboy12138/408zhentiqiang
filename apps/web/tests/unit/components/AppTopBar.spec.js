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

describe('AppTopBar', () => {
  it('marks the active workspace tab with class and aria-current', async () => {
    const { default: AppTopBar } = await import('../../../src/components/AppTopBar.vue')
    const { app, container } = await mountComponent(AppTopBar, {
      workspaceMode: 'mockExam'
    })

    const mockExamButton = container.querySelector('.segmented-nav button:nth-child(1)')
    const wrongBookButton = container.querySelector('.segmented-nav button:nth-child(2)')

    expect(mockExamButton?.className).toContain('active')
    expect(mockExamButton?.getAttribute('aria-current')).toBe('page')
    expect(wrongBookButton?.className).not.toContain('active')
    expect(wrongBookButton?.hasAttribute('aria-current')).toBe(false)

    app.unmount()
  })

  it('renders the current exam entry only when explicitly enabled', async () => {
    const { default: AppTopBar } = await import('../../../src/components/AppTopBar.vue')
    const mounted = await mountComponent(AppTopBar, {
      workspaceMode: 'mockExam',
      isLoggedIn: true,
      showCurrentExamEntry: true
    })

    expect(mounted.container.querySelector('.current-exam-link')).not.toBeNull()
    expect(mounted.container.querySelector('.current-exam-link')?.getAttribute('title')).toContain('当前科目')
    mounted.app.unmount()

    const hidden = await mountComponent(AppTopBar, {
      workspaceMode: 'mockExam',
      isLoggedIn: true,
      showCurrentExamEntry: false
    })

    expect(hidden.container.querySelector('.current-exam-link')).toBeNull()
    hidden.app.unmount()
  })
})
