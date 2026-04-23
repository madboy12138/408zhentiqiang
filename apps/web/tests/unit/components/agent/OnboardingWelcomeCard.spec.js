import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../../../src/services/agentClient', () => ({
  postOnboardingSkipToPlan: vi.fn()
}))

import OnboardingWelcomeCard from '../../../../src/components/agent/cards/OnboardingWelcomeCard.vue'
import { postOnboardingSkipToPlan } from '../../../../src/services/agentClient'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(OnboardingWelcomeCard, props)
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

function makeCard(overrides = {}) {
  return {
    card_id: 'card-1',
    card_type: 'onboarding_welcome',
    state: 'active',
    payload: {
      steps: [
        { id: 'self_assessment', label: '自评', status: 'active' },
        { id: 'diagnostic', label: '诊断', status: 'pending' },
        { id: 'plan', label: '计划', status: 'pending' }
      ]
    },
    ...overrides
  }
}

describe('OnboardingWelcomeCard', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    vi.clearAllMocks()
  })

  it('renders the skip button in active state', () => {
    const wrapper = mountComponent({ card: makeCard() })
    const button = wrapper.host.querySelector('.skip-btn')
    expect(button).not.toBeNull()
    expect(button.textContent.trim()).toContain('先用模板跳过')
    wrapper.unmount()
  })

  it('is hidden when card is archived', () => {
    const wrapper = mountComponent({ card: makeCard({ state: 'archived' }) })
    expect(wrapper.host.querySelector('.onboarding-card')).toBeNull()
    wrapper.unmount()
  })

  it('calls postOnboardingSkipToPlan when skip button clicked', async () => {
    postOnboardingSkipToPlan.mockResolvedValue({ plan_card: { confidence_level: 'low' } })
    const wrapper = mountComponent({ card: makeCard() })
    wrapper.host.querySelector('.skip-btn').click()
    await nextTick()
    await Promise.resolve()
    expect(postOnboardingSkipToPlan).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('surfaces error message when skip fails', async () => {
    postOnboardingSkipToPlan.mockRejectedValue(new Error('计划正在生成中'))
    const wrapper = mountComponent({ card: makeCard() })
    wrapper.host.querySelector('.skip-btn').click()
    await nextTick()
    await Promise.resolve()
    await nextTick()
    expect(wrapper.host.querySelector('.inline-error').textContent).toContain('计划正在生成中')
    wrapper.unmount()
  })

  it('disables the button while request is in flight', async () => {
    let resolveFn
    postOnboardingSkipToPlan.mockReturnValue(
      new Promise((resolve) => {
        resolveFn = resolve
      })
    )
    const wrapper = mountComponent({ card: makeCard() })
    const button = wrapper.host.querySelector('.skip-btn')
    button.click()
    await nextTick()
    expect(button.disabled).toBe(true)
    expect(button.textContent.trim()).toContain('生成中')
    resolveFn({})
    await Promise.resolve()
    await nextTick()
    expect(button.disabled).toBe(false)
    wrapper.unmount()
  })
})
