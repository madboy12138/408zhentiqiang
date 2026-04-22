import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import FollowupActionsBar from '../../../../src/components/agent/parts/FollowupActionsBar.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(FollowupActionsBar, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

describe('FollowupActionsBar', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('copies the assistant answer for copy_answer', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText }
    })
    const wrapper = mountComponent({
      messageText: '这是一段回答',
      actions: [{ action_id: 'copy_answer', label: '复制回答', enabled: true }]
    })

    wrapper.host.querySelector('button').click()
    await nextTick()
    await Promise.resolve()

    expect(writeText).toHaveBeenCalledWith('这是一段回答')
    wrapper.unmount()
  })

  it('emits close for close_inline and ignores disabled actions', async () => {
    const onClose = vi.fn()
    const wrapper = mountComponent({
      onClose,
      actions: [
        { action_id: 'view_analysis', label: '看详细解析', enabled: false, reason: '即将上线' },
        { action_id: 'close_inline', label: '返回题目', enabled: true }
      ]
    })
    const buttons = wrapper.host.querySelectorAll('button')

    buttons[0].click()
    buttons[1].click()
    await nextTick()

    expect(buttons[0].disabled).toBe(true)
    expect(onClose).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })
})
