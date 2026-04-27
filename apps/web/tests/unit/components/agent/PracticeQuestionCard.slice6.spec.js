import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

const routerPush = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: routerPush
  })
}))

import PracticeQuestionCard from '../../../../src/components/agent/cards/PracticeQuestionCard.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(PracticeQuestionCard, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

function practiceCard(overrides = {}) {
  return {
    card_id: 'practice-card',
    card_type: 'question_card',
    state: 'submitted',
    payload: {
      sequence_number: 1,
      total_questions: 10,
      question_uid: 'q-inline',
      section: 'DS',
      title: '单链表',
      stem: '为什么单链表要找前驱？',
      options: [
        { key: 'A', text: '需要前驱' },
        { key: 'B', text: '随机访问' }
      ],
      selected: 'A',
      correct: true,
      correct_answer: 'A',
      analysis: '单链表只能顺序访问。'
    },
    actions: [{ action_id: 'ask_agent', label: '问 Agent', handler: 'server' }],
    ...overrides
  }
}

describe('PracticeQuestionCard slice 6 ask_agent', () => {
  afterEach(() => {
    routerPush.mockReset()
    document.body.innerHTML = ''
  })

  it('shows ask_agent only for submitted cards and routes the question back to Home', async () => {
    const submitAction = vi.fn().mockResolvedValue({
      result: { source_card_id: 'practice-card', source_card_type: 'question_card' }
    })
    const wrapper = mountComponent({
      card: practiceCard(),
      submitAction
    })

    const askButton = Array.from(wrapper.host.querySelectorAll('button')).find((button) => button.textContent === '问 Agent')
    expect(askButton).toBeTruthy()
    askButton.click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'practice-card',
      actionId: 'ask_agent',
      payload: {}
    })
    expect(routerPush).toHaveBeenCalledWith({
      name: 'agent',
      query: {
        exam: '408',
        source_card_id: 'practice-card',
        source_card_type: 'question_card'
      }
    })
    wrapper.unmount()
  })

  it('does not show ask_agent before submission even when actions contain it', () => {
    const wrapper = mountComponent({
      card: practiceCard({
        state: 'pre_submit',
        payload: {
          ...practiceCard().payload,
          selected: '',
          correct: false
        }
      }),
      submitAction: vi.fn()
    })

    expect(wrapper.host.textContent).not.toContain('问 Agent')
    expect(wrapper.host.textContent).toContain('提交答案')
    wrapper.unmount()
  })
})
