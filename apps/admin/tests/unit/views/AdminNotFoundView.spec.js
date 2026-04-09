import { afterEach, describe, expect, it } from 'vitest'
import { createApp } from 'vue'

import AdminNotFoundView from '../../../src/views/AdminNotFoundView.vue'

function mountAdminNotFoundView() {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const app = createApp(AdminNotFoundView)
  app.component('RouterLink', {
    props: ['to'],
    template: '<a :href="to"><slot /></a>'
  })
  app.mount(container)

  return {
    app,
    container,
    unmount() {
      app.unmount()
      container.remove()
    }
  }
}

describe('AdminNotFoundView', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders a clear error message and a link back to authoring', () => {
    const view = mountAdminNotFoundView()

    expect(view.container.textContent).toContain('管理端地址不存在')
    expect(view.container.textContent).toContain('已经从当前后台契约中移除')
    expect(view.container.querySelector('a')?.getAttribute('href')).toBe('/authoring')

    view.unmount()
  })
})
