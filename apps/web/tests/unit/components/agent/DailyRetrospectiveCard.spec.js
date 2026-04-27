import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import DailyRetrospectiveCard from '../../../../src/components/agent/cards/DailyRetrospectiveCard.vue'

function mountComponent(props) {
  const host = document.createElement('div')
  document.body.appendChild(host)
  const app = createApp(DailyRetrospectiveCard, props)
  app.mount(host)
  return {
    host,
    unmount() {
      app.unmount()
      host.remove()
    }
  }
}

function retrospectiveCard(overrides = {}) {
  return {
    card_id: 'retrospective-card',
    state: 'active',
    payload: {
      retrospective_id: 'retro-1',
      local_date: '2026-04-21',
      status: 'active',
      summary_error: '',
      segments: {
        header: {
          total_minutes: 92,
          activity_count: 17
        },
        plan_completion: {
          rate: 0.6,
          tasks: [
            { task_id: 'task-1', title: '线性表练习', status: 'done' },
            { task_id: 'task-2', title: '复习错题', status: 'partial', rolled_to_date: '2026-04-22' }
          ]
        },
        evidence: {
          practice: { session_count: 1 },
          review: { session_count: 2 },
          concept_explained: { turn_count: 4 },
          diagnostic: { completed: false },
          self_assessment: { submitted: true },
          plan_adoption: { count: 3 }
        },
        deviation: {
          aligned_pct: 0.82,
          ad_hoc_pct: 0.18,
          deviation_point_ids: ['OS.process.2.1']
        },
        mastery: {
          top_improved: [{ point_id: 'DS.list.1', delta: 0.15 }],
          top_dropped: [{ point_id: 'CN.ip.2', delta: -0.1 }]
        },
        wrong_book: {
          added_count: 3
        },
        streak: {
          current_streak_days: 4,
          longest_streak_days: 7,
          previous_best_hit_today: false
        }
      },
      agent_summary: {
        affirmation: '今天完成度不错。',
        issue: '计划内偏差集中在操作系统。',
        suggestion: '明天优先复习错题。'
      },
      next_day_suggestions: ['先做错题复盘', '再补薄弱点', '最后做计划收束'],
      user_reflection_text: ''
    },
    actions: [
      { action_id: 'add_reflection', label: '补一段反思' },
      { action_id: 'generate_next_day_plan', label: '生成明日计划' },
      { action_id: 'skip_next_plan', label: '自己调' }
    ],
    ...overrides
  }
}

describe('DailyRetrospectiveCard', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    vi.useRealTimers()
  })

  it('renders pending state as a skeleton', () => {
    const wrapper = mountComponent({
      card: retrospectiveCard({
        state: 'pending'
      })
    })

    expect(wrapper.host.querySelector('.card-skeleton')).toBeTruthy()
    expect(wrapper.host.querySelector('button')).toBeNull()
    wrapper.unmount()
  })

  it('renders active state and submits all three actions with the expected payloads', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const wrapper = mountComponent({
      card: retrospectiveCard(),
      submitAction
    })

    expect(wrapper.host.textContent).toContain('2026-04-21')
    expect(wrapper.host.textContent).toContain('今天完成度不错。')
    expect(wrapper.host.textContent).toContain('先做错题复盘')

    const textarea = wrapper.host.querySelector('textarea')
    textarea.value = '今天反思一下节奏。'
    textarea.dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()

    const buttons = Array.from(wrapper.host.querySelectorAll('button'))
    buttons.find((button) => button.textContent.includes('补一段反思')).click()
    await nextTick()
    await Promise.resolve()

    buttons.find((button) => button.textContent.includes('生成明日计划')).click()
    await nextTick()
    await Promise.resolve()

    buttons.find((button) => button.textContent.includes('自己调')).click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenNthCalledWith(1, {
      cardId: 'retrospective-card',
      actionId: 'add_reflection',
      payload: {
        text: '今天反思一下节奏。'
      }
    })
    expect(submitAction).toHaveBeenNthCalledWith(2, {
      cardId: 'retrospective-card',
      actionId: 'generate_next_day_plan',
      payload: {}
    })
    expect(submitAction).toHaveBeenNthCalledWith(3, {
      cardId: 'retrospective-card',
      actionId: 'skip_next_plan',
      payload: {}
    })
    wrapper.unmount()
  })

  it('renders active fallback state with summary error text', () => {
    const wrapper = mountComponent({
      card: retrospectiveCard({
        state: 'active',
        payload: {
          ...retrospectiveCard().payload,
          summary_error: 'Agent 暂时无法生成评价。'
        }
      })
    })

    expect(wrapper.host.textContent).toContain('Agent 暂时无法生成评价。')
    expect(wrapper.host.textContent).toContain('生成异常')
    wrapper.unmount()
  })

  it('renders plan adjustment candidates and submits candidate actions', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const baseCard = retrospectiveCard()
    const wrapper = mountComponent({
      card: retrospectiveCard({
        payload: {
          ...baseCard.payload,
          plan_adjustment_candidates: [
            {
              candidate_id: 'candidate-1',
              title: '复习：线性表练习',
              target_date: '2026-04-22',
              question_uids: ['q-1', 'q-2'],
              point_ids: ['408-DS-P1'],
              next_suggestion: '建议复盘本次错题。'
            }
          ]
        },
        actions: [
          ...baseCard.actions,
          { action_id: 'adopt_plan_candidate', label: '加入计划', handler: 'server' },
          { action_id: 'dismiss_plan_candidate', label: '忽略建议', handler: 'server' }
        ]
      }),
      submitAction
    })

    expect(wrapper.host.textContent).toContain('待确认计划建议')
    expect(wrapper.host.textContent).toContain('复习：线性表练习')
    expect(wrapper.host.textContent).toContain('建议复盘本次错题。')

    const buttons = Array.from(wrapper.host.querySelectorAll('button'))
    buttons.find((button) => button.textContent.includes('加入计划')).click()
    await nextTick()
    await Promise.resolve()

    buttons.find((button) => button.textContent.includes('忽略建议')).click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenNthCalledWith(1, {
      cardId: 'retrospective-card',
      actionId: 'adopt_plan_candidate',
      payload: {
        candidate_id: 'candidate-1'
      }
    })
    expect(submitAction).toHaveBeenNthCalledWith(2, {
      cardId: 'retrospective-card',
      actionId: 'dismiss_plan_candidate',
      payload: {
        candidate_id: 'candidate-1'
      }
    })
    wrapper.unmount()
  })

  it('renders load reduction plan candidates in retrospective', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const baseCard = retrospectiveCard()
    const wrapper = mountComponent({
      card: retrospectiveCard({
        payload: {
          ...baseCard.payload,
          plan_adjustment_candidates: [
            {
              candidate_id: 'candidate-load-1',
              kind: 'load_reduction',
              title: '为补做任务减负',
              next_suggestion: '建议跳过低优先级任务。',
              primary_action_label: '采纳减负',
              estimated_minutes_delta: 35,
              affected_task_ids: ['task-1'],
              affected_task_titles: ['低优先讲解']
            }
          ]
        },
        actions: [
          ...baseCard.actions,
          { action_id: 'adopt_plan_candidate', label: '加入计划', handler: 'server' },
          { action_id: 'dismiss_plan_candidate', label: '忽略建议', handler: 'server' }
        ]
      }),
      submitAction
    })

    expect(wrapper.host.textContent).toContain('采纳减负')
    expect(wrapper.host.textContent).toContain('跳过 1 项任务')
    expect(wrapper.host.textContent).toContain('减少 35 分钟')

    Array.from(wrapper.host.querySelectorAll('button'))
      .find((button) => button.textContent.includes('采纳减负'))
      .click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'retrospective-card',
      actionId: 'adopt_plan_candidate',
      payload: {
        candidate_id: 'candidate-load-1'
      }
    })
    wrapper.unmount()
  })

  it('renders grouped review plan candidates in retrospective', async () => {
    const submitAction = vi.fn().mockResolvedValue({ status: 'ok' })
    const baseCard = retrospectiveCard()
    const wrapper = mountComponent({
      card: retrospectiveCard({
        payload: {
          ...baseCard.payload,
          plan_adjustment_candidates: [
            {
              candidate_id: 'candidate-group-1',
              kind: 'review_group',
              is_group: true,
              title: '复习：数组与顺序表',
              point_name: '数组与顺序表',
              question_uids: ['q-1', 'q-2', 'q-3'],
              child_candidate_ids: ['child-1', 'child-2'],
              source_breakdown: {
                plan_policy_low_practice_score: 1,
                plan_policy_wrong_book_backlog: 1
              },
              metrics: { child_count: 2, question_count: 3 },
              explanation: '已合并 2 条同类复习建议，来源：单次低分、错题积压。',
              primary_action_label: '加入聚合复习'
            }
          ],
          plan_adjustment_governance: {
            visible_count: 1,
            hidden_child_count: 2
          }
        },
        actions: [
          ...baseCard.actions,
          { action_id: 'adopt_plan_candidate', label: '加入计划', handler: 'server' },
          { action_id: 'dismiss_plan_candidate', label: '忽略建议', handler: 'server' }
        ]
      }),
      submitAction
    })

    expect(wrapper.host.textContent).toContain('加入聚合复习')
    expect(wrapper.host.textContent).toContain('数组与顺序表')
    expect(wrapper.host.textContent).toContain('2 条建议')
    expect(wrapper.host.textContent).toContain('3 道错题')

    Array.from(wrapper.host.querySelectorAll('button'))
      .find((button) => button.textContent.includes('加入聚合复习'))
      .click()
    await nextTick()
    await Promise.resolve()

    expect(submitAction).toHaveBeenCalledWith({
      cardId: 'retrospective-card',
      actionId: 'adopt_plan_candidate',
      payload: {
        candidate_id: 'candidate-group-1'
      }
    })
    wrapper.unmount()
  })

  it('renders completed state as read-only', () => {
    const baseCard = retrospectiveCard()
    const wrapper = mountComponent({
      card: retrospectiveCard({
        state: 'completed',
        payload: {
          ...baseCard.payload,
          user_reflection_text: '昨天偏离主要来自临时加练。',
          next_plan_summary: {
            tasks_added: 3
          },
          segments: {
            ...baseCard.payload.segments,
            streak: {
              ...baseCard.payload.segments.streak,
              previous_best_hit_today: true
            }
          }
        }
      })
    })

    expect(wrapper.host.textContent).toContain('已完成')
    expect(wrapper.host.textContent).toContain('今日刷新最长记录')
    expect(wrapper.host.textContent).toContain('昨日反思')
    expect(wrapper.host.textContent).toContain('昨天偏离主要来自临时加练。')
    expect(wrapper.host.textContent).toContain('已生成明日计划 3 项任务')
    expect(wrapper.host.querySelectorAll('button').length).toBe(0)
    wrapper.unmount()
  })
})
