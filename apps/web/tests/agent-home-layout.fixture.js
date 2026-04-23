import { expect } from '@playwright/test'

const HOME_THREAD_ID = 'home-thread-layout'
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

function longConversationEvents() {
  const events = []
  let eventId = 1

  for (let index = 0; index < 26; index += 1) {
    const role = index % 2 === 0 ? 'assistant' : 'user'
    const messageId = `layout-message-${index}`
    events.push({
      id: String(eventId),
      event: 'message.start',
      data: { message_id: messageId, role }
    })
    eventId += 1
    events.push({
      id: String(eventId),
      event: 'content.delta',
      data: {
        message_id: messageId,
        index: 0,
        type: 'text',
        text_delta: `${role === 'assistant' ? '布局回复' : '用户追问'} ${index + 1}：这是一段用于撑起会话高度的内容，验证底部输入栏不会被长对话挤出视口。`
      }
    })
    eventId += 1
    events.push({
      id: String(eventId),
      event: 'message.end',
      data: { message_id: messageId, stop_reason: 'complete', finished_at: NOW }
    })
    eventId += 1
  }

  return events
}

export async function setupLongAgentHomeConversation(page) {
  await page.addInitScript(() => {
    window.sessionStorage.setItem(
      'auth.session.v1',
      JSON.stringify({
        user: {
          id: 42,
          account: 'layout_user',
          name: '布局验收用户'
        },
        accessToken: 'layout-token',
        refreshToken: 'layout-refresh'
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
      await fulfillSse(route, lastEventId ? [] : longConversationEvents())
      return
    }

    await route.continue()
  })
}

export async function expectAgentHomeViewportLayout(page) {
  await page.goto('/agent')
  await expect(page.locator('.agent-chat-shell')).toBeVisible()
  await expect(page.locator('.message-row')).toHaveCount(26)

  const metrics = await page.evaluate(() => {
    const pageNode = document.querySelector('.agent-page')
    const sidebarNode = document.querySelector('.agent-timeline-sidebar')
    const feedNode = document.querySelector('.chat-feed')
    const composerNode = document.querySelector('.home-composer')
    const chipIconNode = document.querySelector('.chip-icon')
    const chipGlyphNode = document.querySelector('.chip-glyph svg')
    const pageBox = pageNode.getBoundingClientRect()
    const sidebarBox = sidebarNode.getBoundingClientRect()
    const composerBox = composerNode.getBoundingClientRect()
    const chipIconBox = chipIconNode.getBoundingClientRect()
    const chipGlyphBox = chipGlyphNode.getBoundingClientRect()
    const feedStyle = window.getComputedStyle(feedNode)
    const scrollingElement = document.scrollingElement

    return {
      viewportHeight: window.innerHeight,
      pageTop: pageBox.top,
      pageBottom: pageBox.bottom,
      pageOverflowY: window.getComputedStyle(pageNode).overflowY,
      sidebarWidth: sidebarBox.width,
      documentClientHeight: scrollingElement.clientHeight,
      documentScrollHeight: scrollingElement.scrollHeight,
      feedClientHeight: feedNode.clientHeight,
      feedScrollHeight: feedNode.scrollHeight,
      feedOverflowY: feedStyle.overflowY,
      chipIconWidth: chipIconBox.width,
      chipIconHeight: chipIconBox.height,
      chipGlyphWidth: chipGlyphBox.width,
      chipGlyphHeight: chipGlyphBox.height,
      composerTop: composerBox.top,
      composerBottom: composerBox.bottom
    }
  })

  expect(metrics.pageTop).toBeGreaterThanOrEqual(0)
  expect(metrics.pageBottom).toBeLessThanOrEqual(metrics.viewportHeight + 1)
  expect(metrics.pageOverflowY).toBe('hidden')
  expect(metrics.sidebarWidth).toBeGreaterThanOrEqual(320)
  expect(metrics.documentScrollHeight).toBeLessThanOrEqual(metrics.documentClientHeight + 1)
  expect(metrics.feedOverflowY).toBe('auto')
  expect(metrics.feedScrollHeight).toBeGreaterThan(metrics.feedClientHeight)
  expect(metrics.chipIconWidth).toBeGreaterThanOrEqual(34)
  expect(metrics.chipIconHeight).toBeGreaterThanOrEqual(34)
  expect(metrics.chipGlyphWidth).toBeGreaterThanOrEqual(16)
  expect(metrics.chipGlyphHeight).toBeGreaterThanOrEqual(16)
  expect(metrics.composerTop).toBeGreaterThanOrEqual(0)
  expect(metrics.composerBottom).toBeLessThanOrEqual(metrics.viewportHeight + 1)
}
