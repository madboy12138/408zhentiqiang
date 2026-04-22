import { expect, test } from '@playwright/test'

const HOME_THREAD_ID = 'home-thread-slice7'
const RETRO_CARD_ID = 'retrospective-card-slice7'
const RETRO_ID = 'retrospective-row-slice7'
const PLAN_CARD_ID = 'plan-card-slice7'
const NOW = '2026-04-22T10:00:00.000Z'

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization,content-type,last-event-id,cache-control,accept',
  'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
  'Access-Control-Max-Age': '600'
}

function encodeSse(events) {
  return events
    .map((item) => {
      const lines = [
        `id: ${item.id}`,
        `event: ${item.event}`,
        `data: ${JSON.stringify(item.data)}`
      ]
      return `${lines.join('\n')}\n\n`
    })
    .join('')
}

function fulfillJson(route, payload, status = 200) {
  return route.fulfill({
    status,
    headers: {
      ...corsHeaders,
      'Content-Type': 'application/json; charset=utf-8'
    },
    body: JSON.stringify(payload)
  })
}

function fulfillSse(route, events) {
  return route.fulfill({
    status: 200,
    headers: {
      ...corsHeaders,
      'Content-Type': 'text/event-stream; charset=utf-8',
      'Cache-Control': 'no-cache'
    },
    body: encodeSse(events)
  })
}

function buildThread() {
  return {
    id: HOME_THREAD_ID,
    user_id: 42,
    kind: 'home',
    parent_thread_id: null,
    title: null,
    created_at: NOW,
    updated_at: NOW
  }
}

function buildRetrospectiveCard() {
  return {
    type: 'card',
    card_id: RETRO_CARD_ID,
    card_type: 'daily_retrospective',
    card_version: '1.0',
    state: 'pending',
    payload: {
      retrospective_id: RETRO_ID,
      local_date: '2026-04-21',
      status: 'pending',
      summary_error: null,
      segments: {
        header: {
          total_minutes: 92,
          activity_count: 17
        },
        plan_completion: {
          rate: 0.6,
          tasks: [
            { task_id: 'task-1', title: '线性表练习', status: 'done' },
            { task_id: 'task-2', title: '进程错题复习', status: 'partial', rolled_to_date: '2026-04-23' }
          ]
        },
        evidence: {
          practice: { session_count: 1, correct: 7, total: 10, duration_ms: 1200000 },
          review: { session_count: 1, correct: 8, total: 10, mastered_added: 2, duration_ms: 900000 },
          concept_explained: { turn_count: 4, duration_ms: 600000 },
          diagnostic: { completed: false, count: 0 },
          self_assessment: { submitted: false, count: 0 },
          plan_adoption: { count: 0 }
        },
        deviation: {
          aligned_pct: 0.82,
          ad_hoc_pct: 0.18,
          deviation_point_ids: ['408-OS-P1']
        },
        mastery: {
          top_improved: [{ point_id: '408-DS-P1', delta: 0.15 }],
          top_dropped: []
        },
        wrong_book: {
          added_count: 3,
          point_ids: ['408-DS-P1']
        },
        streak: {
          current_streak_days: 4,
          longest_streak_days: 7,
          previous_best_hit_today: false
        }
      },
      agent_summary: null,
      next_day_suggestions: [],
      user_reflection_text: null,
      next_plan_summary: null
    },
    actions: [],
    meta: {
      source: 'system',
      journey: 'journey_8_daily_retrospective'
    }
  }
}

function buildGreetingCard() {
  return {
    type: 'card',
    card_id: 'greeting-card-slice7',
    card_type: 'greeting',
    card_version: '1.0',
    state: 'active',
    payload: {
      title: '连续学习 4 天',
      message: '今天从一个小任务开始，保持节奏。',
      streak_days: 4,
      pinned_cards_ref: []
    },
    actions: [],
    meta: {
      source: 'system',
      journey: 'journey_2_daily_first_open'
    }
  }
}

function buildPlanCard() {
  return {
    type: 'card',
    card_id: PLAN_CARD_ID,
    card_type: 'plan_card',
    card_version: '1.0',
    state: 'completed',
    payload: {
      plan_id: 'plan-slice7',
      valid_from: '2026-04-21',
      valid_to: '2026-05-04',
      rationale: 'Slice 7 验收计划',
      tasks: []
    },
    actions: [],
    meta: {
      source: 'system',
      journey: 'journey_1_onboarding',
      exam_code: '408'
    }
  }
}

function initialEvents() {
  return [
    {
      id: '1',
      event: 'message.start',
      data: { message_id: 'retro-message-slice7', role: 'assistant' }
    },
    {
      id: '2',
      event: 'content.delta',
      data: {
        message_id: 'retro-message-slice7',
        index: 0,
        type: 'card',
        card: buildRetrospectiveCard()
      }
    },
    {
      id: '3',
      event: 'message.end',
      data: { message_id: 'retro-message-slice7', finished_at: NOW }
    },
    {
      id: '4',
      event: 'message.start',
      data: { message_id: 'greeting-message-slice7', role: 'assistant' }
    },
    {
      id: '5',
      event: 'content.delta',
      data: {
        message_id: 'greeting-message-slice7',
        index: 0,
        type: 'card',
        card: buildGreetingCard()
      }
    },
    {
      id: '6',
      event: 'message.end',
      data: { message_id: 'greeting-message-slice7', finished_at: NOW }
    },
    {
      id: '7',
      event: 'content.delta',
      data: {
        message_id: 'plan-message-slice7',
        index: 0,
        type: 'card',
        card: buildPlanCard()
      }
    },
    {
      id: '8',
      event: 'card.update',
      data: {
        card_id: RETRO_CARD_ID,
        patch: {
          state: 'active',
          payload: {
            status: 'active',
            summary_error: null,
            agent_summary: {
              affirmation: '昨天完成 92 分钟学习，计划完成度达到 60%。',
              issue: '临时安排占 18%，操作系统进程部分需要回到计划内。',
              suggestion: '明天先复习错题，再补一组线性表练习。'
            },
            next_day_suggestions: ['复习进程错题', '完成线性表练习']
          },
          actions: [
            { action_id: 'generate_next_day_plan', label: '生成明日计划', kind: 'primary', handler: 'server' },
            { action_id: 'skip_next_plan', label: '自己调', kind: 'secondary', handler: 'server' },
            { action_id: 'add_reflection', label: '补一段反思', kind: 'ghost', handler: 'server' }
          ]
        },
        updated_at: NOW
      }
    }
  ]
}

function completedEvents() {
  return [
    {
      id: '10',
      event: 'card.update',
      data: {
        card_id: RETRO_CARD_ID,
        patch: {
          state: 'completed',
          actions: [],
          payload: {
            status: 'completed',
            next_plan_summary: {
              tasks_added: 3,
              rolled_from_yesterday: 1
            }
          }
        },
        updated_at: NOW
      }
    },
    {
      id: '11',
      event: 'card.update',
      data: {
        card_id: PLAN_CARD_ID,
        patch: {
          payload: {
            tasks: [
              {
                id: 'task-next-1',
                date: '2026-04-23',
                section: 'DS',
                task_type: 'practice',
                title: '线性表补强练习',
                estimated_minutes: 30,
                completed: false
              }
            ]
          }
        },
        updated_at: NOW
      }
    }
  ]
}

function reflectionEvents() {
  return [
    {
      id: '9',
      event: 'card.update',
      data: {
        card_id: RETRO_CARD_ID,
        patch: {
          payload: {
            user_reflection_text: '昨天偏离主要来自临时加练。'
          }
        },
        updated_at: NOW
      }
    }
  ]
}

test('Slice 7 验收：复盘卡优先于问候、SSE 激活并生成明日计划', async ({ page }) => {
  const actionRequests = []

  await page.addInitScript(() => {
    window.sessionStorage.setItem(
      'auth.session.v1',
      JSON.stringify({
        user: {
          id: 42,
          account: 'slice7_user',
          name: 'Slice7 验收用户'
        },
        accessToken: 'slice7-token',
        refreshToken: 'slice7-refresh'
      })
    )
  })

  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const url = new URL(request.url())

    if (request.method() === 'OPTIONS') {
      await route.fulfill({ status: 204, headers: corsHeaders })
      return
    }

    if (url.pathname === '/api/v1/threads' && request.method() === 'POST') {
      await fulfillJson(route, buildThread())
      return
    }

    if (url.pathname === `/api/v1/threads/${HOME_THREAD_ID}/stream` && request.method() === 'GET') {
      const lastEventId = request.headers()['last-event-id'] || ''
      const lastAction = actionRequests.at(-1)?.action_id
      if (!lastEventId) {
        await fulfillSse(route, initialEvents())
        return
      }
      await fulfillSse(route, lastAction === 'generate_next_day_plan' ? completedEvents() : reflectionEvents())
      return
    }

    if (url.pathname === '/api/v1/cards/action' && request.method() === 'POST') {
      const payload = request.postDataJSON()
      actionRequests.push(payload)
      await fulfillJson(route, {
        card_id: RETRO_CARD_ID,
        action_id: payload.action_id,
        status: 'ok',
        result: {
          next_plan_tasks_added: payload.action_id === 'generate_next_day_plan' ? 3 : undefined,
          rolled_count: payload.action_id === 'generate_next_day_plan' ? 1 : undefined
        }
      })
      return
    }

    await route.continue()
  })

  await page.goto('/agent')

  const chatShell = page.locator('.agent-chat-shell')
  await expect(page.getByRole('heading', { name: 'Agent 工作台' })).toBeVisible()
  await expect(chatShell.getByText('2026-04-21')).toBeVisible()
  await expect(chatShell.getByText('92 分钟', { exact: true })).toBeVisible()
  await expect(chatShell.getByText('17 项活动', { exact: true })).toBeVisible()
  await expect(chatShell.getByText('昨天完成 92 分钟学习，计划完成度达到 60%。')).toBeVisible()
  await expect(chatShell.getByText('复习进程错题')).toBeVisible()
  await expect(chatShell.getByText('连续学习 4 天')).toBeVisible()

  const retroIndex = await chatShell.getByText('2026-04-21').evaluate((node) => node.getBoundingClientRect().top)
  const greetingIndex = await chatShell.getByText('连续学习 4 天').evaluate((node) => node.getBoundingClientRect().top)
  expect(retroIndex).toBeLessThan(greetingIndex)

  await page.getByPlaceholder('补一段反思').fill('昨天偏离主要来自临时加练。')
  await page.getByRole('button', { name: '补一段反思' }).click()
  await expect.poll(() => actionRequests.length).toBe(1)

  await page.getByRole('button', { name: '生成明日计划' }).click()
  await expect(chatShell.getByText('已生成明日计划 3 项任务')).toBeVisible()
  await expect(chatShell.getByText('线性表补强练习')).toBeVisible()

  expect(actionRequests[0]).toMatchObject({
    card_id: RETRO_CARD_ID,
    action_id: 'add_reflection',
    payload: {
      text: '昨天偏离主要来自临时加练。'
    }
  })
  expect(actionRequests[1]).toMatchObject({
    card_id: RETRO_CARD_ID,
    action_id: 'generate_next_day_plan',
    payload: {}
  })
})
