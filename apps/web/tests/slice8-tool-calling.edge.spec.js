import { expect, test } from '@playwright/test'

const HOME_THREAD_ID = 'home-thread-slice8'
const INLINE_THREAD_ID = 'inline-thread-slice8'
const HOME_CARD_ID = 'home-ask-agent-card-slice8'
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

function buildHomeThread() {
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

function buildHomeAskAgentCard() {
  return {
    type: 'card',
    card_id: HOME_CARD_ID,
    card_type: 'home_ask_agent_card',
    card_version: '1.0',
    state: 'active',
    payload: {
      title: '向 Agent 自由提问',
      hint: '问计划、问掌握度、问考纲，都可以。'
    },
    actions: [
      { action_id: 'ask_agent', label: '问 Agent', kind: 'primary', handler: 'server' }
    ],
    pinned: true,
    meta: {
      source: 'system',
      journey: 'journey_7_inline_question'
    }
  }
}

function homeEvents() {
  return [
    {
      id: '1',
      event: 'message.start',
      data: { message_id: 'home-message-slice8', role: 'assistant' }
    },
    {
      id: '2',
      event: 'content.delta',
      data: {
        message_id: 'home-message-slice8',
        index: 0,
        type: 'card',
        card: buildHomeAskAgentCard()
      }
    },
    {
      id: '3',
      event: 'message.end',
      data: { message_id: 'home-message-slice8', stop_reason: 'complete' }
    }
  ]
}

function inlineContextEvents() {
  return [
    {
      id: '1',
      event: 'message.start',
      data: {
        message_id: 'inline-system-slice8',
        role: 'system',
        meta: {
          context_snapshot: {
            source: 'home',
            user_profile: {
              exam_code: null,
              streak_current: 4,
              streak_longest: 7
            },
            today_plan_summary: {
              plan_id: 'plan-slice8',
              tasks_count: 2,
              completed_count: 1,
              pending_titles: ['线性表练习']
            },
            mastery_top3_weak: [
              { point_id: '408-OS-1-1', mastery_score: 0.1 }
            ]
          }
        }
      }
    },
    {
      id: '2',
      event: 'message.end',
      data: { message_id: 'inline-system-slice8', stop_reason: 'complete' }
    }
  ]
}

function inlineEvents() {
  return [
    {
      id: '1',
      event: 'message.start',
      data: {
        message_id: 'user-message-slice8',
        role: 'user',
        meta: {
          context_snapshot: {
            source: 'home',
            user_profile: {
              exam_code: null,
              streak_current: 4,
              streak_longest: 7
            },
            today_plan_summary: {
              plan_id: 'plan-slice8',
              tasks_count: 2,
              completed_count: 1,
              pending_titles: ['线性表练习']
            },
            mastery_top3_weak: [
              { point_id: '408-OS-1-1', mastery_score: 0.1 }
            ]
          }
        }
      }
    },
    {
      id: '2',
      event: 'content.delta',
      data: {
        message_id: 'user-message-slice8',
        index: 0,
        type: 'text',
        text_delta: '我今天有什么计划'
      }
    },
    {
      id: '3',
      event: 'message.end',
      data: { message_id: 'user-message-slice8', stop_reason: 'complete' }
    },
    {
      id: '4',
      event: 'message.start',
      data: { message_id: 'assistant-message-slice8', role: 'assistant' }
    },
    {
      id: '5',
      event: 'tool.call',
      data: {
        message_id: 'assistant-message-slice8',
        tool_call_id: 'call-plan-slice8',
        name: 'get_today_plan',
        arguments: {},
        round: 1
      }
    },
    {
      id: '6',
      event: 'tool.result',
      data: {
        message_id: 'assistant-message-slice8',
        tool_call_id: 'call-plan-slice8',
        result: {
          plan_id: 'plan-slice8',
          tasks_count: 2,
          completed_count: 1,
          tasks: [
            { title: '线性表练习', completed: false },
            { title: '进程错题复习', completed: true }
          ]
        },
        error: null,
        duration_ms: 18
      }
    },
    {
      id: '7',
      event: 'content.delta',
      data: {
        message_id: 'assistant-message-slice8',
        index: 1,
        type: 'text',
        text_delta: '今天有 2 项计划，已完成 1 项。接下来建议先做线性表练习。'
      }
    },
    {
      id: '8',
      event: 'content.delta',
      data: {
        message_id: 'assistant-message-slice8',
        index: 2,
        type: 'followup_actions',
        actions: [
          { action_id: 'copy_answer', label: '复制回答', enabled: true, handler: 'client' },
          { action_id: 'close_inline', label: '返回首页', enabled: true, handler: 'client' }
        ]
      }
    },
    {
      id: '9',
      event: 'message.end',
      data: {
        message_id: 'assistant-message-slice8',
        stop_reason: 'complete',
        token_usage: { prompt: 3, completion: 4 },
        latency_ms: 42
      }
    }
  ]
}

function waitForFlag(predicate) {
  return new Promise((resolve, reject) => {
    const startedAt = Date.now()
    const timer = setInterval(() => {
      if (predicate()) {
        clearInterval(timer)
        resolve()
        return
      }
      if (Date.now() - startedAt > 10_000) {
        clearInterval(timer)
        reject(new Error('Timed out waiting for mocked Slice 8 request state'))
      }
    }, 25)
  })
}

test('Slice 8 验收：首页问 Agent 进入 inline，并渲染 tool.call/tool.result', async ({ page }) => {
  const cardActionRequests = []
  const inlineMessageRequests = []
  let inlineStreamRequests = 0

  await page.addInitScript(() => {
    window.sessionStorage.setItem(
      'auth.session.v1',
      JSON.stringify({
        user: {
          id: 42,
          account: 'slice8_user',
          name: 'Slice8 验收用户'
        },
        accessToken: 'slice8-token',
        refreshToken: 'slice8-refresh'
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
      await fulfillJson(route, buildHomeThread())
      return
    }

    if (url.pathname === `/api/v1/threads/${HOME_THREAD_ID}/stream` && request.method() === 'GET') {
      await fulfillSse(route, homeEvents())
      return
    }

    if (url.pathname === '/api/v1/cards/action' && request.method() === 'POST') {
      const payload = request.postDataJSON()
      cardActionRequests.push(payload)
      await fulfillJson(route, {
        card_id: HOME_CARD_ID,
        action_id: payload.action_id,
        status: 'ok',
        result: {
          thread_id: INLINE_THREAD_ID,
          origin: 'home'
        }
      })
      return
    }

    if (url.pathname === `/api/v1/threads/${INLINE_THREAD_ID}/stream` && request.method() === 'GET') {
      inlineStreamRequests += 1
      if (inlineStreamRequests === 1) {
        await fulfillSse(route, inlineContextEvents())
        return
      }
      await waitForFlag(() => inlineMessageRequests.length > 0)
      await fulfillSse(route, inlineEvents())
      return
    }

    if (url.pathname === `/api/v1/threads/${INLINE_THREAD_ID}/messages` && request.method() === 'POST') {
      const payload = request.postDataJSON()
      inlineMessageRequests.push(payload)
      await fulfillJson(route, {
        message_id: 'user-message-slice8',
        thread_id: INLINE_THREAD_ID
      })
      return
    }

    await route.continue()
  })

  await page.goto('/agent')

  await expect(page.getByRole('heading', { name: 'Agent 工作台' })).toBeVisible()
  await expect(page.getByText('向 Agent 自由提问')).toBeVisible()
  await expect(page.getByText('问计划、问掌握度、问考纲，都可以。')).toBeVisible()

  await page.getByRole('button', { name: '问 Agent' }).click()

  await expect(page).toHaveURL(new RegExp(`/agent/inline/${INLINE_THREAD_ID}$`))
  await expect(page.getByRole('heading', { name: '自由追问' })).toBeVisible()
  expect(cardActionRequests).toHaveLength(1)
  expect(cardActionRequests[0]).toMatchObject({
    card_id: HOME_CARD_ID,
    action_id: 'ask_agent',
    payload: {}
  })

  await page.getByPlaceholder('继续问 Agent...').fill('我今天有什么计划')
  await page.getByRole('button', { name: '发送' }).click()

  await expect(page.getByText('调用了')).toBeVisible()
  await expect(page.getByText('get_today_plan')).toBeVisible()
  await expect(page.getByText('今天有 2 项计划，已完成 1 项。接下来建议先做线性表练习。')).toBeVisible()

  await page.getByText('调用了').click()
  await expect(page.getByText('tasks_count')).toBeVisible()
  await expect(page.locator('pre').filter({ hasText: '线性表练习' })).toBeVisible()
  await expect(page.locator('.followup-actions').getByRole('button', { name: '返回首页' })).toBeVisible()

  expect(inlineMessageRequests).toHaveLength(1)
  expect(inlineMessageRequests[0]).toMatchObject({
    role: 'user',
    content: [{ type: 'text', text: '我今天有什么计划' }]
  })
})
