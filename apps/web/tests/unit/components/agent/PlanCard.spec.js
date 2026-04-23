import { createApp } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'

import PlanCard from '../../../../src/components/agent/cards/PlanCard.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(PlanCard, props)
  const vm = app.mount(host)
  return {
    app,
    host,
    vm,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

function makeCard(payloadOverrides = {}, stateOverrides = {}) {
  return {
    card_id: 'plan-1',
    card_type: 'plan_card',
    state: 'active',
    payload: {
      scope: 'goal',
      plan_id: 'plan-xyz',
      rationale: '基于诊断结果生成。',
      tasks: [],
      ...payloadOverrides
    },
    ...stateOverrides
  }
}

describe('PlanCard confidence_level rendering', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders high confidence badge', () => {
    const wrapper = mountComponent({ card: makeCard({ confidence_level: 'high' }) })
    const chip = wrapper.host.querySelector('.confidence-chip')
    expect(chip).not.toBeNull()
    expect(chip.dataset.level).toBe('high')
    expect(chip.textContent.trim()).toBe('高置信')
    expect(wrapper.host.querySelector('.confidence-hint')).toBeNull()
    wrapper.unmount()
  })

  it('renders medium confidence badge without low-confidence hint', () => {
    const wrapper = mountComponent({ card: makeCard({ confidence_level: 'medium' }) })
    const chip = wrapper.host.querySelector('.confidence-chip')
    expect(chip.dataset.level).toBe('medium')
    expect(chip.textContent.trim()).toBe('中等置信')
    expect(wrapper.host.querySelector('.confidence-hint')).toBeNull()
    wrapper.unmount()
  })

  it('renders low confidence badge AND the improvement hint', () => {
    const wrapper = mountComponent({ card: makeCard({ confidence_level: 'low' }) })
    const chip = wrapper.host.querySelector('.confidence-chip')
    expect(chip.dataset.level).toBe('low')
    expect(chip.textContent.trim()).toBe('低置信')
    const hint = wrapper.host.querySelector('.confidence-hint')
    expect(hint).not.toBeNull()
    expect(hint.textContent).toContain('补充自评')
    wrapper.unmount()
  })

  it('skips the confidence chip entirely when value is unknown', () => {
    const wrapper = mountComponent({ card: makeCard({ confidence_level: 'bogus' }) })
    expect(wrapper.host.querySelector('.confidence-chip')).toBeNull()
    wrapper.unmount()
  })

  it('skips the confidence chip when field is absent (backward compatible)', () => {
    const wrapper = mountComponent({ card: makeCard() })
    expect(wrapper.host.querySelector('.confidence-chip')).toBeNull()
    wrapper.unmount()
  })
})
