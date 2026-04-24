import { expect, test } from '@playwright/test'
import { createCredentials, deleteAccountByApi, getAccessToken, registerAccount } from './helpers/userSession'

const HOME_THREAD_ID = 'home-thread-auth-refresh'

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

async function openLoginDialog(page) {
  await page.goto('/')
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page.getByRole('dialog', { name: '登录' })).toBeVisible()
}

async function setupAgentHomeRoutes(page) {
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    const authHeader = request.headers().authorization || ''

    if (request.method() === 'OPTIONS') {
      await route.fulfill({ status: 204, headers: corsHeaders })
      return
    }

    if (url.pathname === '/api/v1/threads' && request.method() === 'POST') {
      if (authHeader.includes('expired-access-token')) {
        await fulfillJson(route, { detail: { code: 'invalid_token', message: '登录状态已失效' } }, 401)
        return
      }
      await fulfillJson(route, {
        id: HOME_THREAD_ID,
        user_id: 42,
        kind: 'home',
        parent_thread_id: null,
        title: null,
        created_at: '2026-04-24T10:00:00.000Z',
        updated_at: '2026-04-24T10:00:00.000Z'
      })
      return
    }

    if (url.pathname === `/api/v1/threads/${HOME_THREAD_ID}/stream` && request.method() === 'GET') {
      await fulfillSse(route, [
        {
          id: '1',
          event: 'message.start',
          data: { message_id: 'refresh-message', role: 'assistant' }
        },
        {
          id: '2',
          event: 'content.delta',
          data: {
            message_id: 'refresh-message',
            index: 0,
            type: 'text',
            text: '续期后工作台已连接。'
          }
        },
        {
          id: '3',
          event: 'message.end',
          data: { message_id: 'refresh-message', stop_reason: 'complete' }
        }
      ])
      return
    }

    await route.continue()
  })
}

test.describe.serial('AgentHome 登录续期 Edge 测试', () => {
  test('access token 失效后会自动 refresh 并保持在 AgentHome', async ({ page, request }) => {
    const credentials = createCredentials('refresh_agent_user', '续期测试员')
    let cleanupToken = ''

    try {
      await setupAgentHomeRoutes(page)
      await openLoginDialog(page)
      await registerAccount(page, credentials)

      cleanupToken = await getAccessToken(page)
      expect(cleanupToken).not.toBe('')

      await page.evaluate(() => {
        const raw = sessionStorage.getItem('auth.session.v1')
        if (!raw) return
        const parsed = JSON.parse(raw)
        parsed.accessToken = 'expired-access-token'
        sessionStorage.setItem('auth.session.v1', JSON.stringify(parsed))
      })

      const refreshResponsePromise = page.waitForResponse((response) => {
        return response.url().includes('/api/v1/auth/refresh') && response.request().method() === 'POST'
      })

      await page.goto('/agent?exam=408')

      const refreshResponse = await refreshResponsePromise
      expect(refreshResponse.ok()).toBeTruthy()
      await expect(page).toHaveURL(/\/agent(?:\?exam=408)?$/)
      await expect(page.locator('.agent-chat-shell')).toBeVisible()
      await expect(page.getByText('续期后工作台已连接。')).toBeVisible()

      const refreshedAccessToken = await getAccessToken(page)
      expect(refreshedAccessToken).not.toBe('')
      expect(refreshedAccessToken).not.toBe('expired-access-token')
      cleanupToken = refreshedAccessToken
    } finally {
      if (cleanupToken) {
        await deleteAccountByApi(request, cleanupToken, credentials.password).catch(() => {})
      }
    }
  })
})
