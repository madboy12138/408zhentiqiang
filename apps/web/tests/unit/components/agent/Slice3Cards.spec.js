import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

const routerPush = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: routerPush
  })
}))

import DiagnosticTestCard from '../../../../src/components/agent/cards/DiagnosticTestCard.vue'
import PlanCard from '../../../../src/components/agent/cards/PlanCard.vue'
import PracticeQuestionCard from '../../../../src/components/agent/cards/PracticeQuestionCard.vue'
import PracticeSummaryCard from '../../../../src/components/agent/cards/PracticeSummaryCard.vue'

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
    card_type: 'diagnostic_test',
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
    routerPush.mockReset()
    document.body.innerHTML = ''
  })

  it('submits diagnostic answers', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const card = diagnosticCard()
    const wrapper = mountComponent(DiagnosticTestCard, { card, submitAction })

    for (const [index, question] of card.payload.questions.entries()) {
      const input = wrapper.host.querySelector(`input[name="diagnostic-diagnostic-card-${question.question_uid}"][value="A"]`)
      expect(input).not.toBeNull()
      input.checked = true
      input.dispatchEvent(new Event('change', { bubbles: true }))
      await nextTick()

      const button = wrapper.host.querySelector('button.primary-btn')
      expect(button.disabled).toBe(false)
      if (index < card.payload.questions.length - 1) {
        button.click()
        await nextTick()
      }
    }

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

  it('renders backend plan generation failure message', () => {
    const wrapper = mountComponent(PlanCard, {
      card: {
        card_id: 'plan-card',
        state: 'active',
        payload: {
          plan_id: '',
          rationale: '计划暂未生成完整。可以稍后重新生成计划。',
          tasks: [],
          error: {
            code: 'missing_tool_call',
            message: '计划生成结果不完整，请点击重新生成。'
          }
        }
      }
    })

    expect(wrapper.host.textContent).toContain('生成失败，可重新生成')
    expect(wrapper.host.textContent).toContain('计划生成结果不完整，请点击重新生成。')
    wrapper.unmount()
  })

  it('starts practice from a practice plan task only', async () => {
    const startPracticeTask = vi.fn().mockResolvedValue({ id: 'practice-thread' })
    const wrapper = mountComponent(PlanCard, {
      card: {
        card_id: 'plan-card',
        state: 'completed',
        payload: {
          plan_id: 'plan-id',
          rationale: '练习计划。',
          tasks: [
            {
              id: 'task-1',
              date: '2026-04-22',
              section: 'DS',
              task_type: 'practice',
              title: '线性表练习',
              estimated_minutes: 40
            },
            {
              id: 'task-2',
              date: '2026-04-22',
              section: 'CO',
              task_type: 'lecture',
              title: '组成原理讲解',
              estimated_minutes: 30
            }
          ]
        }
      },
      startPracticeTask
    })

    const taskButtons = wrapper.host.querySelectorAll('.task-button')
    expect(taskButtons[0].disabled).toBe(false)
    expect(taskButtons[1].disabled).toBe(true)
    taskButtons[0].click()
    await nextTick()
    await Promise.resolve()

    expect(startPracticeTask).toHaveBeenCalledWith(expect.objectContaining({ id: 'task-1' }))
    wrapper.unmount()
  })

  it('submits a practice question answer', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent(PracticeQuestionCard, {
      card: {
        card_id: 'practice-card',
        state: 'active',
        payload: {
          sequence_number: 1,
          total_questions: 10,
          question_uid: 'q-1',
          section: 'DS',
          title: '线性表练习',
          stem: '题干',
          options: [
            { key: 'A', text: '选项 A' },
            { key: 'B', text: '选项 B' }
          ]
        }
      },
      submitAction
    })

    const input = wrapper.host.querySelector('input[value="A"]')
    input.checked = true
    input.dispatchEvent(new Event('change', { bubbles: true }))
    await nextTick()
    wrapper.host.querySelector('button.primary-btn').click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'practice-card',
      actionId: 'submit',
      payload: {
        selected: 'A',
        time_spent_ms: expect.any(Number)
      }
    })
    wrapper.unmount()
  })

  it('renders practice summary action from card actions', async () => {
    const wrapper = mountComponent(PracticeSummaryCard, {
      card: {
        card_id: 'summary-card',
        state: 'active',
        payload: {
          plan_task_title: '线性表 10 题练习',
          correct: 10,
          total: 10,
          accuracy: 1,
          time_spent_ms: 1200,
          wrong_question_uids: [],
          wrong_book_added: 0
        },
        actions: [
          {
            action_id: 'back_to_home',
            label: '回到计划首页',
            kind: 'primary',
            handler: 'client'
          }
        ]
      }
    })

    const button = wrapper.host.querySelector('button.primary-btn')
    expect(wrapper.host.textContent).toContain('10/10')
    expect(wrapper.host.textContent).toContain('100%')
    expect(button.textContent).toBe('回到计划首页')
    button.click()
    await nextTick()

    expect(routerPush).toHaveBeenCalledWith('/agent')
    wrapper.unmount()
  })

  it('submits practice summary review suggestion action', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent(PracticeSummaryCard, {
      card: {
        card_id: 'summary-card',
        state: 'active',
        payload: {
          plan_task_title: '线性表 10 题练习',
          correct: 0,
          total: 10,
          accuracy: 0,
          time_spent_ms: 1200,
          wrong_question_uids: ['q-1'],
          wrong_book_added: 1,
          next_suggestion: '建议先复盘「线性表 10 题练习」里的错题，再安排一次同主题复习。',
          review_task_candidate: {
            question_uids: ['q-1']
          }
        },
        actions: [
          {
            action_id: 'adopt_review_suggestion',
            label: '加入明日复习',
            kind: 'primary',
            handler: 'server'
          },
          {
            action_id: 'back_to_home',
            label: '返回首页',
            kind: 'primary',
            handler: 'client'
          }
        ]
      },
      submitAction
    })

    const buttons = Array.from(wrapper.host.querySelectorAll('button.primary-btn'))
    const adoptButton = buttons.find((button) => button.textContent === '加入明日复习')
    expect(adoptButton).toBeTruthy()
    adoptButton.click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'summary-card',
      actionId: 'adopt_review_suggestion',
      payload: {}
    })
    wrapper.unmount()
  })
})
