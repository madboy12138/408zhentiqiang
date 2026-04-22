import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'

import ToolCallPart from '../../../../src/components/agent/parts/ToolCallPart.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(ToolCallPart, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

describe('ToolCallPart', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders collapsed summary and expands details', async () => {
    const wrapper = mountComponent({
      part: {
        type: 'tool_call',
        tool_call_id: 'call-1',
        name: 'get_today_plan',
        arguments: {},
        result: { tasks_count: 2 },
        status: 'ok',
        duration_ms: 12
      }
    })

    expect(wrapper.host.textContent).toContain('get_today_plan')
    expect(wrapper.host.querySelector('pre')).toBeNull()

    wrapper.host.querySelector('button').click()
    await nextTick()

    expect(wrapper.host.textContent).toContain('tasks_count')
    expect(wrapper.host.querySelector('pre')).toBeTruthy()
    wrapper.unmount()
  })

  it('renders error state', async () => {
    const wrapper = mountComponent({
      part: {
        type: 'tool_call',
        tool_call_id: 'call-2',
        name: 'get_mastery_summary',
        arguments: {},
        error: { code: 'tool_timeout' },
        status: 'error'
      }
    })

    expect(wrapper.host.textContent).toContain('执行失败')
    wrapper.host.querySelector('button').click()
    await nextTick()
    expect(wrapper.host.textContent).toContain('tool_timeout')
    wrapper.unmount()
  })
})
