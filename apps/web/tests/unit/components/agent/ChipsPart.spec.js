import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import ChipsPart from '../../../../src/components/agent/parts/ChipsPart.vue'

function mountComponent(props = {}, listeners = {}) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp({
    render() {
      return h(ChipsPart, {
        ...props,
        ...listeners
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

function makePart(overrides = {}) {
  return {
    type: 'chips',
    chip_set_id: 'onboarding_target',
    suggestions: [
      { id: 'chip_a', label: '考研', value: '我要考研', description: '按 408 建档' },
      { id: 'chip_b', label: '雅思/托福', value: '我要考雅思' }
    ],
    ...overrides
  }
}

describe('ChipsPart', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders a chip button for each suggestion', () => {
    const wrapper = mountComponent({ part: makePart() })
    const buttons = wrapper.host.querySelectorAll('button.chip')
    expect(buttons.length).toBe(2)
    expect(buttons[0].textContent).toContain('考研')
    expect(buttons[0].textContent).toContain('按 408 建档')
    expect(buttons[1].textContent.trim()).toBe('雅思/托福')
    expect(wrapper.host.querySelector('.chips-part').dataset.chipSetId).toBe('onboarding_target')
    wrapper.unmount()
  })

  it('renders nothing when suggestions list is empty', () => {
    const wrapper = mountComponent({ part: { type: 'chips', suggestions: [] } })
    expect(wrapper.host.querySelector('.chips-part')).toBeNull()
    wrapper.unmount()
  })

  it('emits select with the picked chip on click', async () => {
    const onSelect = vi.fn()
    const wrapper = mountComponent({ part: makePart() }, { onSelect })
    wrapper.host.querySelector('button.chip[data-chip-id="chip_a"]').click()
    await nextTick()
    expect(onSelect).toHaveBeenCalledTimes(1)
    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({
      id: 'chip_a',
      label: '考研',
      value: '我要考研',
      chip_set_id: 'onboarding_target'
    }))
    wrapper.unmount()
  })

  it('suppresses select when disabled', async () => {
    const onSelect = vi.fn()
    const wrapper = mountComponent({ part: makePart(), disabled: true }, { onSelect })
    const buttons = wrapper.host.querySelectorAll('button.chip')
    expect([...buttons].every((btn) => btn.disabled)).toBe(true)
    buttons[0].click()
    await nextTick()
    expect(onSelect).not.toHaveBeenCalled()
    wrapper.unmount()
  })
})
