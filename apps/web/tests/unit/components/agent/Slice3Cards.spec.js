import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import DiagnosticTestCard from '../../../../src/components/agent/cards/DiagnosticTestCard.vue'
import OnboardingWelcomeCard from '../../../../src/components/agent/cards/OnboardingWelcomeCard.vue'
import PlanCard from '../../../../src/components/agent/cards/PlanCard.vue'

function mountComponent(component, props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(component, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

function diagnosticCard() {
  return {
    card_id: 'diagnostic-card',
    state: 'active',
    payload: {
      diagnostic_test_id: 'test-id',
      questions: Array.from({ length: 8 }, (_, index) => ({
        sequence_number: index + 1,
        question_uid: `q-${index + 1}`,
        section: ['DS', 'CO', 'OS', 'CN'][index % 4],
        title: `题目 ${index + 1}`,
        stem: `题干 ${index + 1}`,
        options: [
          { key: 'A', text: '选项 A' },
          { key: 'B', text: '选项 B' }
        ]
      }))
    },
    actions: [{ action_id: 'submit', label: '提交诊断' }]
  }
}

describe('Slice 3 agent cards', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders onboarding progress steps', () => {
    const wrapper = mountComponent(OnboardingWelcomeCard, {
      card: {
        state: 'active',
        payload: {
          steps: [
            { id: 'self', label: '基础自评', status: 'done' },
            { id: 'diagnostic', label: '8 题诊断', status: 'active' },
            { id: 'plan', label: '14 天计划', status: 'pending' }
          ]
        }
      }
    })

    expect(wrapper.host.textContent).toContain('基础自评')
    expect(wrapper.host.textContent).toContain('8 题诊断')
    wrapper.unmount()
  })

  it('submits diagnostic answers', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const card = diagnosticCard()
    const wrapper = mountComponent(DiagnosticTestCard, { card, submitAction })

    card.payload.questions.forEach((question) => {
      const input = wrapper.host.querySelector(`input[name="diagnostic-diagnostic-card-${question.question_uid}"][value="A"]`)
      input.checked = true
      input.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await nextTick()

    const button = wrapper.host.querySelector('button.primary-btn')
    expect(button.disabled).toBe(false)
    button.click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'diagnostic-card',
      actionId: 'submit',
      payload: {
        diagnostic_test_id: 'test-id',
        answers: expect.arrayContaining([
          expect.objectContaining({ question_uid: 'q-1', selected: 'A' })
        ])
      }
    })
    wrapper.unmount()
  })

  it('renders plan actions and submits adopt', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent(PlanCard, {
      card: {
        card_id: 'plan-card',
        state: 'active',
        payload: {
          plan_id: 'plan-id',
          rationale: '先补薄弱点，再进入练习。',
          tasks: [
            {
              id: 'task-1',
              date: '2026-04-22',
              section: 'DS',
              task_type: 'practice',
              title: '线性表练习',
              estimated_minutes: 40
            }
          ]
        }
      },
      submitAction
    })

    expect(wrapper.host.textContent).toContain('线性表练习')
    wrapper.host.querySelector('button.primary-btn').click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'plan-card',
      actionId: 'adopt',
      payload: {}
    })
    wrapper.unmount()
  })
})
