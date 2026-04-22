import { expect, test } from '@playwright/test'

const INLINE_THREAD_ID = 'inline-thread-slice9'
const NOW = '2026-04-22T10:00:00.000Z'
const CONCEPT_CARD_ID = 'concept-card-slice9'

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization,content-type,last-event-id,cache-control,accept,idempotency-key',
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

function buildConceptCard() {
  return {
    type: 'card',
    card_id: CONCEPT_CARD_ID,
    card_type: 'concept_explanation_card',
    card_version: '1.0',
    state: 'active',
    payload: {
      concept_explanation_id: '11111111-1111-4111-8111-111111111111',
      point_id: 'ds.tree.bptree',
      point_name: 'B+ 树',
      subject: 'DS',
      chapter: '查找',
      in_today_plan: true,
      alignment: 'pending',
      explanation_md: 'B+ 树是一类多路平衡查找树，内部结点只保存索引，所有数据记录都在叶子结点。叶子结点按关键字有序链接，适合范围查询。',
      generated_at: NOW,
      is_shared: true,
      related_questions: []
    },
    actions: [
      { action_id: 'mark_helpful', label: '有帮助', kind: 'secondary', handler: 'client' },
      {
        action_id: 'practice_with_concept',
        label: '刷 3 题巩固',
        kind: 'primary',
        handler: 'server',
        disabled: true,
        disabled_reason: 'Slice 10 上线后启用'
      }
    ],
    meta: {
      source: 'system',
      journey: 'journey_12_ad_hoc_learning'
    }
  }
}

function inlineContextEvents() {
  return [
    {
      id: '1',
      event: 'message.start',
      data: {
        message_id: 'inline-system-slice9',
        role: 'system',
        meta: {
          context_snapshot: {
            source: 'home',
            user_profile: {
              exam_code: null,
              streak_current: 4,
              streak_longest: 7
            }
          }
        }
      }
    },
    {
      id: '2',
      event: 'message.end',
      data: { message_id: 'inline-system-slice9', stop_reason: 'complete' }
    }
  ]
}

function inlineEvents() {
  return [
    {
      id: '3',
      event: 'message.start',
      data: { message_id: 'user-message-slice9', role: 'user' }
    },
    {
      id: '4',
      event: 'content.delta',
      data: {
        message_id: 'user-message-slice9',
        index: 0,
        type: 'text',
        text_delta: '讲讲 B+ 树'
      }
    },
    {
      id: '5',
      event: 'message.end',
      data: { message_id: 'user-message-slice9', stop_reason: 'complete' }
    },
    {
      id: '6',
      event: 'message.start',
      data: { message_id: 'assistant-message-slice9', role: 'assistant' }
    },
    {
      id: '7',
      event: 'tool.call',
      data: {
        message_id: 'assistant-message-slice9',
        tool_call_id: 'call-classify-slice9',
        name: 'classify_ad_hoc_intent',
        arguments: { query: '讲讲 B+ 树' },
        round: 1
      }
    },
    {
      id: '8',
      event: 'tool.result',
      data: {
        message_id: 'assistant-message-slice9',
        tool_call_id: 'call-classify-slice9',
        result: {
          intent_type: 'learn_concept',
          confidence: 0.94,
          point_ids: ['ds.tree.bptree']
        },
        error: null,
        duration_ms: 12
      }
    },
    {
      id: '9',
      event: 'tool.call',
      data: {
        message_id: 'assistant-message-slice9',
        tool_call_id: 'call-fetch-concept-slice9',
        name: 'fetch_concept_explanation',
        arguments: { point_id: 'ds.tree.bptree' },
        round: 2
      }
    },
    {
      id: '10',
      event: 'content.delta',
      data: {
        message_id: 'assistant-message-slice9',
        index: 1,
        type: 'card',
        card: buildConceptCard()
      }
    },
    {
      id: '11',
      event: 'tool.result',
      data: {
        message_id: 'assistant-message-slice9',
        tool_call_id: 'call-fetch-concept-slice9',
        result: {
          concept_explanation_id: '11111111-1111-4111-8111-111111111111',
          point_id: 'ds.tree.bptree',
          cached: false
        },
        error: null,
        duration_ms: 30
      }
    },
    {
      id: '12',
      event: 'tool.call',
      data: {
        message_id: 'assistant-message-slice9',
        tool_call_id: 'call-write-learning-slice9',
        name: 'write_learning_activity',
        arguments: {
          type: 'concept_explained',
          point_ids: ['ds.tree.bptree'],
          concept_explanation_id: '11111111-1111-4111-8111-111111111111'
        },
        round: 3
      }
    },
    {
      id: '13',
      event: 'card.update',
      data: {
        card_id: CONCEPT_CARD_ID,
        patch: {
          payload: {
            alignment: 'aligned',
            in_today_plan: true
          }
        }
      }
    },
    {
      id: '14',
      event: 'tool.result',
      data: {
        message_id: 'assistant-message-slice9',
        tool_call_id: 'call-write-learning-slice9',
        result: {
          alignment: 'aligned',
          learning_activity_id: 'activity-slice9'
        },
        error: null,
        duration_ms: 18
      }
    },
    {
      id: '15',
      event: 'content.delta',
      data: {
        message_id: 'assistant-message-slice9',
        index: 4,
        type: 'text',
        text_delta: '这次学习已计入概念学习记录。'
      }
    },
    {
      id: '16',
      event: 'message.end',
      data: {
        message_id: 'assistant-message-slice9',
        stop_reason: 'complete'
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
        reject(new Error('Timed out waiting for mocked Slice 9 request state'))
      }
    }, 25)
  })
}

test('Slice 9 验收：inline 概念学习渲染 concept_explanation_card', async ({ page }) => {
  const inlineMessageRequests = []
  const cardActionRequests = []
  let inlineStreamRequests = 0

  await page.addInitScript(() => {
    window.sessionStorage.setItem(
      'auth.session.v1',
      JSON.stringify({
        user: {
          id: 42,
          account: 'slice9_user',
          name: 'Slice9 验收用户'
        },
        accessToken: 'slice9-token',
        refreshToken: 'slice9-refresh'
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
        message_id: 'user-message-slice9',
        thread_id: INLINE_THREAD_ID
      })
      return
    }

    if (url.pathname === '/api/v1/cards/action' && request.method() === 'POST') {
      cardActionRequests.push(request.postDataJSON())
      await fulfillJson(route, { status: 'unexpected' })
      return
    }

    await route.continue()
  })

  await page.goto(`/agent/inline/${INLINE_THREAD_ID}`)

  await expect(page.getByRole('heading', { name: '自由追问' })).toBeVisible()
  await page.getByPlaceholder('继续问 Agent...').fill('讲讲 B+ 树')
  await page.getByRole('button', { name: '发送' }).click()

  await expect(page.getByText('B+ 树', { exact: true })).toBeVisible()
  await expect(page.getByText('计划内')).toBeVisible()
  await expect(page.getByText('今日计划')).toBeVisible()
  await expect(page.getByText('叶子结点按关键字有序链接，适合范围查询。')).toBeVisible()
  await expect(page.getByRole('button', { name: '刷 3 题巩固' })).toBeDisabled()

  await page.getByRole('button', { name: '有帮助' }).click()
  await expect(page.getByRole('button', { name: '已标记有帮助' })).toHaveAttribute('aria-pressed', 'true')
  expect(cardActionRequests).toHaveLength(0)

  expect(inlineMessageRequests).toHaveLength(1)
  expect(inlineMessageRequests[0]).toMatchObject({
    role: 'user',
    content: [{ type: 'text', text: '讲讲 B+ 树' }]
  })
})
