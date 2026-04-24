import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const apiClientState = vi.hoisted(() => ({
  requestJson: vi.fn()
}))

const authStorageState = vi.hoisted(() => ({
  clearAuthSession: vi.fn(),
  readAuthSession: vi.fn(),
  writeAuthSession: vi.fn()
}))

vi.mock('../../../src/services/apiClient', () => ({
  requestJson: apiClientState.requestJson
}))

vi.mock('../../../src/adapters/authSessionStorage', () => authStorageState)

describe('agent client', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    apiClientState.requestJson.mockReset()
    authStorageState.clearAuthSession.mockReset()
    authStorageState.readAuthSession.mockReset()
    authStorageState.writeAuthSession.mockReset()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('sends agent requests to the agent base url', async () => {
    authStorageState.readAuthSession.mockReturnValue({
      user: { id: 7, account: 'alice' },
      accessToken: 'token-1',
      refreshToken: 'refresh-1'
    })

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ id: 'thread-1', user_id: 7, kind: 'home' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' }
      })
    )
    vi.stubGlobal('fetch', fetchMock)

    const { requestAgentJson, buildAgentThreadStreamUrl } = await import('../../../src/services/agentClient.js')

    await requestAgentJson('/api/v1/threads', {
      method: 'POST',
      data: {
        kind: 'home',
        client: 'web'
      }
    })

    expect(fetchMock).toHaveBeenCalledWith(
      'http://127.0.0.1:8100/api/v1/threads',
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({
          Authorization: 'Bearer token-1'
        })
      })
    )
    expect(buildAgentThreadStreamUrl('thread-1')).toBe('http://127.0.0.1:8100/api/v1/threads/thread-1/stream')
  })

  it('refreshes the access token through the api client and retries the agent request', async () => {
    authStorageState.readAuthSession.mockReturnValue({
      user: { id: 7, account: 'alice' },
      accessToken: 'token-1',
      refreshToken: 'refresh-1'
    })
    apiClientState.requestJson.mockResolvedValue({
      accessToken: 'token-2',
      refreshToken: 'refresh-2'
    })

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: 'token expired' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' }
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: 'thread-1', user_id: 7, kind: 'home' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' }
        })
      )
    vi.stubGlobal('fetch', fetchMock)

    const { requestAgentJson } = await import('../../../src/services/agentClient.js')

    const result = await requestAgentJson('/api/v1/threads', {
      method: 'POST',
      data: {
        kind: 'home',
        client: 'web'
      }
    })

    expect(apiClientState.requestJson).toHaveBeenCalledWith(
      '/api/v1/auth/refresh',
      expect.objectContaining({
        method: 'POST',
        data: {
          refreshToken: 'refresh-1'
        }
      })
    )
    expect(authStorageState.writeAuthSession).toHaveBeenCalledWith({
      user: { id: 7, account: 'alice' },
      accessToken: 'token-2',
      refreshToken: 'refresh-2'
    })
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      'http://127.0.0.1:8100/api/v1/threads',
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: 'Bearer token-2'
        })
      })
    )
    expect(result).toEqual({ id: 'thread-1', user_id: 7, kind: 'home' })
  })

  it('postOnboardingSkipToPlan hits /api/v1/onboarding/skip-to-plan with empty body', async () => {
    authStorageState.readAuthSession.mockReturnValue({
      user: { id: 7, account: 'alice' },
      accessToken: 'token-1',
      refreshToken: 'refresh-1'
    })

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          plan_card: {
            card_id: 'plan-1',
            payload: { confidence_level: 'low' },
            meta: { is_first_plan: true }
          }
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    )
    vi.stubGlobal('fetch', fetchMock)

    const { postOnboardingSkipToPlan } = await import('../../../src/services/agentClient.js')
    const result = await postOnboardingSkipToPlan()

    expect(fetchMock).toHaveBeenCalledWith(
      'http://127.0.0.1:8100/api/v1/onboarding/skip-to-plan',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({}),
        headers: expect.objectContaining({
          Authorization: 'Bearer token-1',
          'Content-Type': 'application/json'
        })
      })
    )
    expect(result.plan_card.payload.confidence_level).toBe('low')
    expect(result.plan_card.meta.is_first_plan).toBe(true)
  })

  it('postSnippetQuestion hits the no-persistence snippet endpoint', async () => {
    authStorageState.readAuthSession.mockReturnValue({
      user: { id: 7, account: 'alice' },
      accessToken: 'token-1',
      refreshToken: 'refresh-1'
    })

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          answer_md: '这段是在解释顺序访问。',
          model: 'deepseek-v4-pro',
          latency_ms: 12
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    )
    vi.stubGlobal('fetch', fetchMock)

    const { postSnippetQuestion } = await import('../../../src/services/agentClient.js')
    const result = await postSnippetQuestion({
      thread_id: 'thread-1',
      card_id: 'card-1',
      card_type: 'question_card',
      selection_text: '只能顺序访问',
      surrounding_text: '单链表只能顺序访问'
    })

    expect(fetchMock).toHaveBeenCalledWith(
      'http://127.0.0.1:8100/api/v1/agent/snippet-question',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          thread_id: 'thread-1',
          card_id: 'card-1',
          card_type: 'question_card',
          selection_text: '只能顺序访问',
          surrounding_text: '单链表只能顺序访问'
        }),
        headers: expect.objectContaining({
          Authorization: 'Bearer token-1',
          'Content-Type': 'application/json'
        })
      })
    )
    expect(result.answer_md).toBe('这段是在解释顺序访问。')
  })
})
