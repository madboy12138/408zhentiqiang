import { createApp } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

const routerPush = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: routerPush
  })
}))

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
    routerPush.mockReset()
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

  it('shows failed generation title and disables adopt when plan has no tasks', () => {
    const wrapper = mountComponent({
      card: makeCard({
        plan_id: 'plan-empty',
        tasks: [],
        error: {
          code: 'missing_tool_call',
          message: '计划生成结果不完整，请点击重新生成。'
        }
      })
    })

    expect(wrapper.host.textContent).toContain('生成失败，可重新生成')
    expect(wrapper.host.textContent).toContain('计划生成结果不完整，请点击重新生成。')
    const adoptButton = Array.from(wrapper.host.querySelectorAll('button'))
      .find((button) => button.textContent.trim() === '采纳计划')
    expect(adoptButton).not.toBeUndefined()
    expect(adoptButton.disabled).toBe(true)
    wrapper.unmount()
  })

  it('renders compact exam context from card meta without a switch button', () => {
    const wrapper = mountComponent({
      card: makeCard(
        {
          tasks: [
            {
              id: 'task-1',
              date: '2026-04-24',
              section: 'DS',
              task_type: 'practice',
              title: '线性表练习',
              estimated_minutes: 25
            }
          ]
        },
        {
          meta: {
            exam_code: '408'
          }
        }
      )
    })

    const examCard = wrapper.host.querySelector('.plan-exam-context')
    expect(examCard).not.toBeNull()
    expect(examCard.textContent).toContain('408 计科')
    expect(examCard.textContent).toContain('计算机学科专业基础')
    expect(examCard.querySelector('.enter-exam-button')).toBeNull()
    expect(examCard.querySelector('.workspace-card-actions')).toBeNull()
    wrapper.unmount()
  })

  it('does not render exam context without an exam code', () => {
    const wrapper = mountComponent({
      card: makeCard({
        tasks: [
          {
            id: 'task-1',
            date: '2026-04-24',
            section: 'DS',
            task_type: 'practice',
            title: '线性表练习',
            estimated_minutes: 25
          }
        ]
      })
    })

    expect(wrapper.host.querySelector('.plan-exam-context')).toBeNull()
    expect(wrapper.host.textContent).toContain('线性表练习')
    wrapper.unmount()
  })

  it('opens mock exam tasks from the task button', () => {
    const wrapper = mountComponent({
      card: makeCard(
        {
          tasks: [
            {
              id: 'mock-task-1',
              date: '2026-04-24',
              section: 'DS',
              task_type: 'mock_exam',
              title: '2025 年整卷模考',
              estimated_minutes: 180,
              mock_exam_year: 2025
            }
          ]
        },
        {
          meta: {
            exam_code: '408'
          }
        }
      )
    })

    const taskButton = wrapper.host.querySelector('.task-button')
    expect(taskButton.textContent).toContain('模考')
    expect(taskButton.textContent).toContain('进入模考')
    expect(taskButton.disabled).toBe(false)

    taskButton.click()

    expect(routerPush).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: {
        exam: '408',
        year: '2025'
      }
    })
    wrapper.unmount()
  })

  it('disables mock exam tasks without a mock exam year', () => {
    const wrapper = mountComponent({
      card: makeCard(
        {
          tasks: [
            {
              id: 'mock-task-1',
              date: '2026-04-24',
              section: 'DS',
              task_type: 'mock_exam',
              title: '整卷模考',
              estimated_minutes: 180
            }
          ]
        },
        {
          meta: {
            exam_code: '408'
          }
        }
      )
    })

    const taskButton = wrapper.host.querySelector('.task-button')
    expect(taskButton.disabled).toBe(true)
    taskButton.click()
    expect(routerPush).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('renders task status and submits manual status actions', async () => {
    const submitAction = vi.fn().mockResolvedValue({})
    const wrapper = mountComponent({
      submitAction,
      card: makeCard({
        tasks: [
          {
            id: 'task-1',
            date: '2026-04-24',
            section: 'DS',
            task_type: 'lecture',
            title: '线性表讲解',
            estimated_minutes: 40,
            status: 'rolled_over'
          }
        ]
      })
    })

    expect(wrapper.host.querySelector('.task-status').textContent.trim()).toBe('待补做')
    const actionButtons = Array.from(wrapper.host.querySelectorAll('.task-status-actions button'))
    actionButtons.find((button) => button.textContent.trim() === '完成').click()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'plan-1',
      actionId: 'set_task_status',
      payload: {
        task_id: 'task-1',
        status: 'done'
      }
    })
    wrapper.unmount()
  })

  it('submits rollover decision with candidate task ids', async () => {
    const submitAction = vi.fn().mockResolvedValue({})
    const wrapper = mountComponent({
      submitAction,
      card: makeCard({
        rollover: {
          variant: 'with_rollover',
          task_count: 2,
          task_ids: ['task-1', 'task-2']
        },
        tasks: []
      })
    })

    const buttons = Array.from(wrapper.host.querySelectorAll('.rollover-actions button'))
    buttons.find((button) => button.textContent.trim() === '挪到下周').click()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'plan-1',
      actionId: 'rollover_decision',
      payload: {
        decision: 'next_week',
        task_ids: ['task-1', 'task-2']
      }
    })
    wrapper.unmount()
  })
})
