import { expect, test } from '@playwright/test'

const HOME_THREAD_ID = 'home-thread-slice4-temp'
const PRACTICE_THREAD_ID = 'practice-thread-slice4-temp'
const PLAN_TASK_ID = 'task-practice-slice4-temp'
const QUESTION_CARD_ID = 'practice-question-card-slice4-temp'
const SESSION_ID = 'practice-session-slice4-temp'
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

function buildThread({ id, kind, parentThreadId = null }) {
  return {
    id,
    user_id: 42,
    kind,
    parent_thread_id: parentThreadId,
    title: null,
    created_at: NOW,
    updated_at: NOW
  }
}

function buildPlanCard() {
  return {
    type: 'card',
    card_id: 'plan-card-slice4-temp',
    card_type: 'plan_card',
    card_version: '1.0',
    state: 'active',
    payload: {
      plan_id: 'plan-slice4-temp',
      valid_from: '2026-04-22',
      valid_to: '2026-05-05',
      rationale: 'Slice 4 临时验收计划',
      tasks: [
        {
          id: PLAN_TASK_ID,
          date: '2026-04-22',
          section: 'DS',
          task_type: 'practice',
          title: '线性表 10 题练习',
          estimated_minutes: 30,
          point_ids: ['408-DS-P1'],
          narrative: '完成 10 题学习模式练习',
          sort_order: 1,
          completed: false
        },
        {
          id: 'task-lecture-slice4-temp',
          date: '2026-04-22',
          section: 'CO',
          task_type: 'lecture',
          title: '组成原理讲解',
          estimated_minutes: 20,
          sort_order: 2,
          completed: false
        }
      ]
    },
    actions: [],
    meta: {
      source: 'system',
      journey: 'journey_1_onboarding',
      exam_code: '408'
    }
  }
}

function buildQuestionCard() {
  return {
    type: 'card',
    card_id: QUESTION_CARD_ID,
    card_type: 'practice_question',
    card_version: '1.0',
    state: 'active',
    payload: {
      session_id: SESSION_ID,
      plan_task_id: PLAN_TASK_ID,
      sequence_number: 1,
      total_questions: 10,
      question_uid: 'q-slice4-temp-1',
      exam_code: '408',
      section: 'DS',
      title: '线性表选择题',
      stem: '以下哪项是线性表的特点？',
      options: [
        { key: 'A', text: '元素存在前驱后继关系' },
        { key: 'B', text: '只能存储数字' },
        { key: 'C', text: '必须连续存储' },
        { key: 'D', text: '不能插入删除' }
      ],
      point_ids: ['408-DS-P1']
    },
    actions: [
      {
        action_id: 'submit',
        label: '提交',
        kind: 'primary',
        handler: 'server'
      }
    ],
    meta: {
      source: 'system',
      journey: 'journey_5_practice',
      exam_code: '408'
    }
  }
}

function buildSummaryCard() {
  return {
    type: 'card',
    card_id: 'practice-summary-card-slice4-temp',
    card_type: 'practice_summary',
    card_version: '1.0',
    state: 'completed',
    payload: {
      session_id: SESSION_ID,
      plan_task_id: PLAN_TASK_ID,
      plan_task_title: '线性表 10 题练习',
      correct: 10,
      total: 10,
      accuracy: 1,
      time_spent_ms: 1200,
      wrong_question_uids: [],
      wrong_book_added: 0,
      next_suggestion: '返回首页查看下一项计划任务。'
    },
    actions: [
      {
        action_id: 'back_to_home',
        kind: 'primary',
        handler: 'client'
      }
    ],
    meta: {
      source: 'system',
      journey: 'journey_5_practice',
      exam_code: '408'
    }
  }
}

function homeEvents() {
  return [
    {
      id: '1',
      event: 'message.start',
      data: {
        message_id: 'home-message-slice4-temp',
        role: 'assistant',
        meta: { journey: 'journey_1_onboarding' }
      }
    },
    {
      id: '2',
      event: 'content.delta',
      data: {
        message_id: 'home-message-slice4-temp',
        index: 0,
        type: 'card',
        card: buildPlanCard()
      }
    },
    {
      id: '3',
      event: 'message.end',
      data: {
        message_id: 'home-message-slice4-temp',
        finished_at: NOW
      }
    }
  ]
}

function firstQuestionEvents() {
  return [
    {
      id: '1',
      event: 'message.start',
      data: {
        message_id: 'practice-question-message-slice4-temp',
        role: 'assistant',
        meta: { journey: 'journey_5_practice' }
      }
    },
    {
      id: '2',
      event: 'content.delta',
      data: {
        message_id: 'practice-question-message-slice4-temp',
        index: 0,
        type: 'card',
        card: buildQuestionCard()
      }
    },
    {
      id: '3',
      event: 'message.end',
      data: {
        message_id: 'practice-question-message-slice4-temp',
        finished_at: NOW
      }
    }
  ]
}

function submittedSummaryEvents() {
  return [
    {
      id: '4',
      event: 'card.update',
      data: {
        card_id: QUESTION_CARD_ID,
        patch: {
          state: 'submitted',
          payload: {
            submitted: true,
            selected: 'A',
            correct: true,
            correct_answer: 'A',
            answer: 'A',
            analysis: '线性表元素之间存在逻辑前驱后继关系。',
            time_spent_ms: 1200
          },
          actions: []
        },
        updated_at: NOW
      }
    },
    {
      id: '5',
      event: 'message.start',
      data: {
        message_id: 'practice-summary-message-slice4-temp',
        role: 'assistant',
        meta: { journey: 'journey_5_practice' }
      }
    },
    {
      id: '6',
      event: 'content.delta',
      data: {
        message_id: 'practice-summary-message-slice4-temp',
        index: 0,
        type: 'card',
        card: buildSummaryCard()
      }
    },
    {
      id: '7',
      event: 'message.end',
      data: {
        message_id: 'practice-summary-message-slice4-temp',
        finished_at: NOW
      }
    }
  ]
}

test('Slice 4 临时验收：plan task 打开练习线程并完成题卡提交', async ({ page }) => {
  let practiceThreadRequest = null
  let submitRequest = null

  await page.addInitScript(() => {
    window.sessionStorage.setItem(
      'auth.session.v1',
      JSON.stringify({
        user: {
          id: 42,
          account: 'slice4_temp_user',
          name: 'Slice4 临时用户'
        },
        accessToken: 'slice4-temp-token',
        refreshToken: 'slice4-temp-refresh'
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
      const payload = request.postDataJSON()
      if (payload.kind === 'home') {
        await fulfillJson(route, buildThread({ id: HOME_THREAD_ID, kind: 'home' }))
        return
      }

      if (payload.kind === 'practice') {
        practiceThreadRequest = payload
        await fulfillJson(
          route,
          buildThread({
            id: PRACTICE_THREAD_ID,
            kind: 'practice',
            parentThreadId: HOME_THREAD_ID
          })
        )
        return
      }
    }

    if (url.pathname === `/api/v1/threads/${HOME_THREAD_ID}/stream` && request.method() === 'GET') {
      await fulfillSse(route, homeEvents())
      return
    }

    if (url.pathname === `/api/v1/threads/${PRACTICE_THREAD_ID}/stream` && request.method() === 'GET') {
      const lastEventId = request.headers()['last-event-id'] || ''
      await fulfillSse(route, lastEventId ? submittedSummaryEvents() : firstQuestionEvents())
      return
    }

    if (url.pathname === '/api/v1/cards/action' && request.method() === 'POST') {
      submitRequest = request.postDataJSON()
      await fulfillJson(route, {
        card_id: QUESTION_CARD_ID,
        action_id: 'submit',
        status: 'ok',
        result: {
          session_id: SESSION_ID,
          question_uid: 'q-slice4-temp-1',
          selected: 'A',
          correct: true,
          finished: true
        }
      })
      return
    }

    await route.continue()
  })

  await page.goto('/agent')

  await expect(page.getByRole('heading', { name: 'Agent 工作台' })).toBeVisible()
  await expect(page.getByRole('button', { name: /线性表 10 题练习/ })).toBeEnabled()
  await expect(page.getByRole('button', { name: /组成原理讲解/ })).toBeDisabled()

  await page.getByRole('button', { name: /线性表 10 题练习/ }).click()
  await expect(page).toHaveURL(new RegExp(`/agent/practice/${PRACTICE_THREAD_ID}$`))
  await expect(page.getByRole('heading', { name: '计划练习' })).toBeVisible()
  await expect(page.getByText('线性表选择题')).toBeVisible()
  await expect(page.getByText('1/10')).toBeVisible()

  await page.locator(`input[name="${`practice-${QUESTION_CARD_ID}`}"][value="A"]`).check()
  await page.getByRole('button', { name: '提交答案' }).click()

  await expect(page.getByText('回答正确')).toBeVisible()
  await expect(page.getByText('10/10')).toBeVisible()
  await expect(page.getByText('100%')).toBeVisible()
  await expect(page.getByRole('main').getByRole('button', { name: '返回首页' })).toBeVisible()

  expect(practiceThreadRequest).toMatchObject({
    kind: 'practice',
    parent_thread_id: HOME_THREAD_ID,
    ref: {
      plan_task_id: PLAN_TASK_ID
    }
  })
  expect(submitRequest).toMatchObject({
    card_id: QUESTION_CARD_ID,
    action_id: 'submit',
    payload: {
      selected: 'A'
    }
  })
  expect(submitRequest.idempotency_key).toEqual(expect.any(String))
  expect(submitRequest.idempotency_key.length).toBeGreaterThan(0)
  expect(submitRequest.payload.time_spent_ms).toEqual(expect.any(Number))
  expect(submitRequest.payload.time_spent_ms).toBeGreaterThanOrEqual(0)
})
