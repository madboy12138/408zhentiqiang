import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

const routerPush = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: routerPush
  })
}))

import PlanCard from '../../../../src/components/agent/cards/PlanCard.vue'
import ReviewQuestionCard from '../../../../src/components/agent/cards/ReviewQuestionCard.vue'
import ReviewSummaryCard from '../../../../src/components/agent/cards/ReviewSummaryCard.vue'
import WrongBookCard from '../../../../src/components/agent/cards/WrongBookCard.vue'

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

describe('Slice 5 agent cards', () => {
  afterEach(() => {
    routerPush.mockReset()
    document.body.innerHTML = ''
  })

  it('starts review from the wrong book card', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent(WrongBookCard, {
      card: {
        card_id: 'wrong-book-card',
        state: 'active',
        payload: {
          due_today_count: 7,
          total_open_count: 23,
          recent_added_count: 3
        }
      },
      submitAction
    })

    await nextTick()
    expect(wrapper.host.textContent).toContain('今日到期')
    expect(wrapper.host.textContent).toContain('+3 新')
    expect(wrapper.host.querySelector('button.primary-btn').textContent).toContain('开始复习')
    wrapper.host.querySelector('button.primary-btn').click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'wrong-book-card',
      actionId: 'start_review',
      payload: {}
    })
    wrapper.unmount()
  })

  it('keeps the wrong book entry visible when no review is due', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent(WrongBookCard, {
      card: {
        card_id: 'wrong-book-card',
        state: 'active',
        payload: {
          due_today_count: 0,
          total_open_count: 12
        }
      },
      submitAction
    })

    await nextTick()
    expect(wrapper.host.textContent).toContain('今天暂无到期')
    expect(wrapper.host.textContent).toContain('当前没有到期错题')
    const button = wrapper.host.querySelector('button.primary-btn')
    expect(button.textContent).toContain('暂无到期')
    expect(button.disabled).toBe(false)

    wrapper.unmount()
  })

  it('submits review questions with elapsed time', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent(ReviewQuestionCard, {
      card: {
        card_id: 'review-question-card',
        state: 'active',
        payload: {
          sequence_number: 3,
          total_questions: 10,
          question_uid: 'q-review-3',
          section: 'DS',
          title: '单链表',
          stem: '以下哪项是单链表特点？',
          options: [
            { key: 'A', text: '只能顺序访问' },
            { key: 'B', text: '随机访问更快' }
          ],
          previous_attempt: {
            selected: 'B',
            submitted_at: '2026-04-22T09:00:00+08:00',
            review_count: 2
          }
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
      cardId: 'review-question-card',
      actionId: 'submit',
      payload: {
        selected: 'A',
        time_spent_ms: expect.any(Number)
      }
    })
    wrapper.unmount()
  })

  it('renders review summary and returns home', async () => {
    const wrapper = mountComponent(ReviewSummaryCard, {
      card: {
        card_id: 'review-summary-card',
        state: 'active',
        payload: {
          plan_task_title: '错题复习',
          correct: 7,
          total: 10,
          accuracy: 0.7,
          time_spent_ms: 420000,
          mastered_added: 2,
          wrong_question_uids: ['q-1', 'q-2'],
          new_next_review_summary: '已处理 10 条，下次复习最早 2026-04-24'
        },
        actions: [
          {
            action_id: 'back_to_home',
            label: '返回首页',
            handler: 'client'
          }
        ]
      }
    })

    expect(wrapper.host.textContent).toContain('70%')
    expect(wrapper.host.textContent).toContain('新增掌握')
    wrapper.host.querySelector('button.primary-btn').click()
    await nextTick()

    expect(routerPush).toHaveBeenCalledWith('/agent')
    wrapper.unmount()
  })

  it('starts review tasks from the plan card', async () => {
    const startReviewTask = vi.fn().mockResolvedValue({ id: 'review-thread-1' })
    const wrapper = mountComponent(PlanCard, {
      card: {
        card_id: 'plan-card',
        state: 'completed',
        payload: {
          plan_id: 'plan-id',
          rationale: '先做错题复习。',
          tasks: [
            {
              id: 'task-review-1',
              date: '2026-04-22',
              section: 'DS',
              task_type: 'review',
              title: '线性表错题复习',
              estimated_minutes: 25
            }
          ]
        }
      },
      startReviewTask
    })

    const taskButton = wrapper.host.querySelector('.task-button')
    expect(taskButton.disabled).toBe(false)
    taskButton.click()
    await nextTick()
    await Promise.resolve()

    expect(startReviewTask).toHaveBeenCalledWith(expect.objectContaining({ id: 'task-review-1' }))
    wrapper.unmount()
  })
})
