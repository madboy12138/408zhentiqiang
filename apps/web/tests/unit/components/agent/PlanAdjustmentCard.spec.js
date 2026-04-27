import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import PlanAdjustmentCard from '../../../../src/components/agent/cards/PlanAdjustmentCard.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(PlanAdjustmentCard, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

function planAdjustmentCard(overrides = {}) {
  return {
    card_id: 'plan-adjustment-card',
    state: 'active',
    payload: {
      pending_count: 1,
      candidates: [
        {
          candidate_id: 'candidate-1',
          kind: 'review_task',
          source: 'plan_policy_low_practice_score',
          title: '复习：线性表练习',
          target_date: '2026-04-28',
          question_uids: ['q-1', 'q-2'],
          point_ids: ['408-DS-P1'],
          next_suggestion: '建议复盘本次错题。'
        }
      ],
      updated_at: '2026-04-27T10:00:00+08:00'
    },
    actions: [
      { action_id: 'adopt_plan_candidate', label: '加入计划', handler: 'server' },
      { action_id: 'dismiss_plan_candidate', label: '忽略', handler: 'server' }
    ],
    ...overrides
  }
}

describe('PlanAdjustmentCard', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders pending candidates and submits both actions', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent({
      card: planAdjustmentCard(),
      submitAction
    })

    expect(wrapper.host.textContent).toContain('待确认计划建议')
    expect(wrapper.host.textContent).toContain('复习：线性表练习')
    expect(wrapper.host.textContent).toContain('建议复盘本次错题。')
    expect(wrapper.host.textContent).toContain('2 道错题')

    const buttons = Array.from(wrapper.host.querySelectorAll('button'))
    buttons.find((button) => button.textContent.includes('加入计划')).click()
    await nextTick()
    await Promise.resolve()

    buttons.find((button) => button.textContent.includes('忽略')).click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenNthCalledWith(1, {
      cardId: 'plan-adjustment-card',
      actionId: 'adopt_plan_candidate',
      payload: {
        candidate_id: 'candidate-1'
      }
    })
    expect(submitAction).toHaveBeenNthCalledWith(2, {
      cardId: 'plan-adjustment-card',
      actionId: 'dismiss_plan_candidate',
      payload: {
        candidate_id: 'candidate-1'
      }
    })
    wrapper.unmount()
  })

  it('renders completed empty state without actions', () => {
    const wrapper = mountComponent({
      card: planAdjustmentCard({
        state: 'completed',
        payload: {
          pending_count: 0,
          candidates: [],
          updated_at: '2026-04-27T10:00:00+08:00'
        },
        actions: []
      })
    })

    expect(wrapper.host.textContent).toContain('暂无待确认计划建议')
    expect(wrapper.host.querySelector('button')).toBeNull()
    wrapper.unmount()
  })

  it('renders load reduction candidates with candidate-specific action label', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent({
      card: planAdjustmentCard({
        payload: {
          pending_count: 1,
          candidates: [
            {
              candidate_id: 'candidate-load-1',
              kind: 'load_reduction',
              source: 'plan_policy_rollover_load_reduction',
              title: '为补做任务减负',
              next_suggestion: '建议跳过低优先级任务。',
              primary_action_label: '采纳减负',
              estimated_minutes_delta: 45,
              affected_task_ids: ['task-1', 'task-2'],
              affected_task_titles: ['低优先讲解', '低优先练习']
            }
          ],
          updated_at: '2026-04-27T10:00:00+08:00'
        }
      }),
      submitAction
    })

    expect(wrapper.host.textContent).toContain('采纳减负')
    expect(wrapper.host.textContent).toContain('跳过 2 项任务')
    expect(wrapper.host.textContent).toContain('减少 45 分钟')
    expect(wrapper.host.textContent).toContain('低优先讲解')

    Array.from(wrapper.host.querySelectorAll('button'))
      .find((button) => button.textContent.includes('采纳减负'))
      .click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'plan-adjustment-card',
      actionId: 'adopt_plan_candidate',
      payload: {
        candidate_id: 'candidate-load-1'
      }
    })
    wrapper.unmount()
  })

  it('renders grouped review candidates', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent({
      card: planAdjustmentCard({
        payload: {
          pending_count: 1,
          candidates: [
            {
              candidate_id: 'candidate-group-1',
              kind: 'review_group',
              is_group: true,
              title: '复习：数组与顺序表',
              point_name: '数组与顺序表',
              primary_point_id: 'ds.linear.array',
              question_uids: ['q-1', 'q-2', 'q-3'],
              child_candidate_ids: ['child-1', 'child-2'],
              source_breakdown: {
                plan_policy_low_practice_score: 1,
                plan_policy_consecutive_low_score: 1
              },
              metrics: { child_count: 2, question_count: 3 },
              explanation: '已合并 2 条同类复习建议，来源：单次低分、连续低分。',
              primary_action_label: '加入聚合复习'
            }
          ],
          governance_summary: {
            visible_count: 1,
            hidden_child_count: 2
          },
          updated_at: '2026-04-27T10:00:00+08:00'
        }
      }),
      submitAction
    })

    expect(wrapper.host.textContent).toContain('复习：数组与顺序表')
    expect(wrapper.host.textContent).toContain('已合并 2 条同类复习建议')
    expect(wrapper.host.textContent).toContain('2 条建议')
    expect(wrapper.host.textContent).toContain('3 道错题')
    expect(wrapper.host.textContent).toContain('加入聚合复习')

    Array.from(wrapper.host.querySelectorAll('button'))
      .find((button) => button.textContent.includes('加入聚合复习'))
      .click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'plan-adjustment-card',
      actionId: 'adopt_plan_candidate',
      payload: {
        candidate_id: 'candidate-group-1'
      }
    })
    wrapper.unmount()
  })
})
