import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import AgentHomeTimelineSidebar from '../../../../src/components/agent/home/AgentHomeTimelineSidebar.vue'

function mountComponent(props = {}) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp({
    render() {
      return h(AgentHomeTimelineSidebar, {
        activeItemId: '',
        filterType: 'all',
        groups: [],
        isLoggedIn: true,
        loading: false,
        query: '',
        userLabel: '测试用户',
        ...props
      })
    }
  })
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

describe('AgentHomeTimelineSidebar', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders grouped timeline cards and emits search/filter/select events', async () => {
    const onSelect = vi.fn()
    const onUpdateQuery = vi.fn()
    const onUpdateFilterType = vi.fn()
    const wrapper = mountComponent({
      groups: [
        {
          label: '今天',
          items: [
            {
              id: 'item-1',
              title: '期末 3 日冲刺',
              subtitle: '5 天 · 18 个任务',
              timeLabel: '14:30',
              tone: 'plan',
              typeLabel: '计划'
            }
          ]
        }
      ],
      'onUpdate:query': onUpdateQuery,
      'onUpdate:filterType': onUpdateFilterType,
      onSelect
    })

    expect(wrapper.host.textContent).toContain('学习助手')
    expect(wrapper.host.textContent).toContain('期末 3 日冲刺')
    expect(wrapper.host.textContent).toContain('1 张卡片')

    const input = wrapper.host.querySelector('input[type="search"]')
    input.value = '期末'
    input.dispatchEvent(new Event('input'))
    await nextTick()
    expect(onUpdateQuery).toHaveBeenCalledWith('期末')

    Array.from(wrapper.host.querySelectorAll('.timeline-filters button'))
      .find((button) => button.textContent === '计划')
      .click()
    await nextTick()
    expect(onUpdateFilterType).toHaveBeenCalledWith('plan')

    wrapper.host.querySelector('.timeline-item').click()
    await nextTick()
    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({
      id: 'item-1',
      title: '期末 3 日冲刺'
    }))

    wrapper.unmount()
  })
})
