import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import HomeAskAgentCard from '../../../../src/components/agent/cards/HomeAskAgentCard.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(HomeAskAgentCard, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

describe('HomeAskAgentCard', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('submits the ask_agent action', async () => {
    const submitAction = vi.fn().mockResolvedValue({ result: { thread_id: 'inline-1' } })
    const wrapper = mountComponent({
      card: {
        card_id: 'card-1',
        state: 'active',
        payload: {
          title: '向 Agent 自由提问',
          hint: '问计划、问掌握度。'
        }
      },
      submitAction
    })

    expect(wrapper.host.textContent).toContain('向 Agent 自由提问')
    wrapper.host.querySelector('button').click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'card-1',
      actionId: 'ask_agent',
      payload: {}
    })
    wrapper.unmount()
  })
})
