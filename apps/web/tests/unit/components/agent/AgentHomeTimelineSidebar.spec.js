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
        userName: '测试用户',
        userAccount: '13800000000',
        userAvatar: '',
        userIdentityLabel: '408 · 当前',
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

    expect(wrapper.host.textContent).toContain('Learning Agent')
    expect(wrapper.host.textContent).toContain('期末 3 日冲刺')
    expect(wrapper.host.textContent).toContain('测试用户')
    expect(wrapper.host.textContent).toContain('408 · 当前')

    const input = wrapper.host.querySelector('input[type="search"]')
    input.value = '期末'
    input.dispatchEvent(new Event('input'))
    await nextTick()
    expect(onUpdateQuery).toHaveBeenCalledWith('期末')

    wrapper.host
      .querySelector('.timeline-filters button[aria-label="计划"]')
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

  it('marks pinned groups with data-pinned and renders a pin glyph', () => {
    const wrapper = mountComponent({
      groups: [
        {
          label: '建档',
          pinned: true,
          items: [
            {
              id: 'plan-pinned',
              title: '考研 2026 · 首份计划',
              subtitle: '14 天保底模板',
              timeLabel: '#1',
              tone: 'plan',
              typeLabel: '计划'
            }
          ]
        },
        {
          label: '今天',
          items: [
            {
              id: 'item-test',
              title: '数据结构练习 8 题',
              subtitle: '练习',
              timeLabel: '14:00',
              tone: 'test',
              typeLabel: '测试'
            }
          ]
        }
      ]
    })

    const sections = wrapper.host.querySelectorAll('.timeline-group')
    expect(sections.length).toBe(2)
    expect(sections[0].dataset.pinned).toBe('true')
    expect(sections[0].querySelector('.group-pin')).not.toBeNull()
    expect(sections[0].textContent).toContain('建档')
    expect(sections[0].textContent).toContain('考研 2026 · 首份计划')
    expect(sections[1].dataset.pinned).toBe('false')
    expect(sections[1].querySelector('.group-pin')).toBeNull()
    wrapper.unmount()
  })
})
