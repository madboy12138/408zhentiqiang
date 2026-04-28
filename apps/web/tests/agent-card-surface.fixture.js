import { expect } from '@playwright/test'

const HOME_THREAD_ID = 'home-thread-surface'
const NOW = '2026-04-24T10:00:00.000Z'

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization,content-type,last-event-id,cache-control,accept',
  'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
  'Access-Control-Max-Age': '600'
}

function encodeSse(events) {
  return events
    .map((item) => [
      `id: ${item.id}`,
      `event: ${item.event}`,
      `data: ${JSON.stringify(item.data)}`
    ].join('\n') + '\n\n')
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

function planCard() {
  return {
    type: 'card',
    card_id: 'surface-plan-card',
    card_type: 'plan_card',
    card_version: '1.0',
    state: 'active',
    payload: {
      scope: 'goal',
      rationale: '按当前节奏先补数据结构。',
      tasks: [
        {
          id: 'task-1',
          date: '2026-04-24',
          section: 'DS',
          task_type: 'practice',
          title: '顺序表练习',
          estimated_minutes: 25
        }
      ]
    },
    actions: []
  }
}

function activeQuestionCard() {
  return {
    type: 'card',
    card_id: 'surface-question-active',
    card_type: 'question_card',
    card_version: '1.0',
    state: 'active',
    payload: {
      context: 'practice',
      sequence_number: 1,
      total_questions: 4,
      question_uid: 'surface-q-1',
      section: 'DS',
      title: '单链表',
      stem: '以下哪项是单链表的特点？',
      options: [
        { key: 'A', text: '只能顺序访问' },
        { key: 'B', text: '随机访问更快' }
      ],
      answer: 'A'
    },
    actions: [{ action_id: 'submit', label: '提交答案', handler: 'server' }]
  }
}

function submittedQuestionCard() {
  return {
    ...activeQuestionCard(),
    card_id: 'surface-question-submitted',
    state: 'submitted',
    payload: {
      ...activeQuestionCard().payload,
      selected: 'A',
      correct: true,
      correct_answer: 'A',
      analysis: '单链表只能顺序访问。'
    },
    actions: [{ action_id: 'ask_agent', label: '问 Agent', handler: 'server' }]
  }
}

function conceptExplanationCard() {
  return {
    type: 'card',
    card_id: 'surface-concept-card',
    card_type: 'concept_explanation_card',
    card_version: '1.0',
    state: 'active',
    payload: {
      concept_explanation_id: 'surface-concept',
      point_id: 'ds.linked-list',
      point_name: '单链表',
      subject: 'DS',
      chapter: '线性表',
      in_today_plan: true,
      alignment: 'aligned',
      explanation_md: '单链表通过指针连接结点，访问第 n 个结点时需要从头顺序走到目标位置。',
      generated_at: NOW,
      is_shared: true,
      related_questions: []
    },
    origin: {
      type: 'analytical',
      label: '来自刚才的单链表练习'
    },
    actions: [{ action_id: 'mark_helpful', label: '有帮助', handler: 'client' }]
  }
}

function surfaceEvents() {
  return [
    { id: '1', event: 'message.start', data: { message_id: 'surface-message', role: 'assistant' } },
    { id: '2', event: 'content.delta', data: { message_id: 'surface-message', index: 0, type: 'card', card: planCard() } },
    { id: '3', event: 'content.delta', data: { message_id: 'surface-message', index: 1, type: 'card', card: activeQuestionCard() } },
    { id: '4', event: 'content.delta', data: { message_id: 'surface-message', index: 2, type: 'card', card: submittedQuestionCard() } },
    { id: '5', event: 'content.delta', data: { message_id: 'surface-message', index: 3, type: 'card', card: conceptExplanationCard() } },
    { id: '6', event: 'message.end', data: { message_id: 'surface-message', stop_reason: 'complete', finished_at: NOW } }
  ]
}

export async function setupAgentCardSurface(page, options = {}) {
  let snippetRequestCount = 0

  await page.addInitScript(() => {
    window.sessionStorage.setItem(
      'auth.session.v1',
      JSON.stringify({
        user: {
          id: 42,
          account: 'surface_user',
          name: 'Surface 用户'
        },
        accessToken: 'surface-token',
        refreshToken: 'surface-refresh'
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

    if (url.pathname === '/api/v1/countdown' && request.method() === 'GET') {
      await fulfillJson(route, {
        examCode: url.searchParams.get('examCode') || '408',
        examDate: '2026-12-26',
        startedAt: '2026-01-01',
        phaseLabel: '基础夯实'
      })
      return
    }

    if (url.pathname === `/api/v1/threads/${HOME_THREAD_ID}/stream` && request.method() === 'GET') {
      const lastEventId = request.headers()['last-event-id'] || ''
      await fulfillSse(route, lastEventId ? [] : surfaceEvents())
      return
    }

    if (url.pathname === '/api/v1/agent/snippet-question' && request.method() === 'POST') {
      snippetRequestCount += 1
      if (options.snippetFailOnce && snippetRequestCount === 1) {
        await fulfillJson(route, { detail: { message: '模拟 snippet 失败' } }, 502)
        return
      }
      await fulfillJson(route, {
        answer_md: '这段是在解释单链表只能顺序访问。',
        model: 'deepseek-v4-pro',
        latency_ms: 8
      })
      return
    }

    await route.continue()
  })
}

export async function openSurfaceCard(page, title) {
  await page.locator('.card-summary-tile').filter({ hasText: title }).first().click()
  await expect(page.locator('.card-workspace-panel')).toBeVisible()
}

export async function closeSurface(page) {
  await page.getByRole('button', { name: '关闭卡片详情' }).click()
  await expect(page.locator('.card-workspace-panel')).toHaveCount(0)
}

export async function selectTextInside(page, selector) {
  await page.locator(selector).first().waitFor()
  await page.evaluate((targetSelector) => {
    const target = document.querySelector(targetSelector)
    const selection = window.getSelection()
    const range = document.createRange()
    range.selectNodeContents(target)
    selection.removeAllRanges()
    selection.addRange(range)
    target.dispatchEvent(new MouseEvent('mouseup', {
      bubbles: true,
      clientX: 160,
      clientY: 180
    }))
  }, selector)
}
