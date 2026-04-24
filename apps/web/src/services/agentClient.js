import { requestJson } from './apiClient'
import { readAuthSession, clearAuthSession, writeAuthSession } from '../adapters/authSessionStorage'
import { resolveAgentBaseUrl } from '../utils/agentBaseUrl'

const AGENT_BASE_URL = resolveAgentBaseUrl()

let refreshPromise = null

function getStoredAccessToken() {
  return readAuthSession()?.accessToken || ''
}

function buildHeaders({ headers = {}, accessToken = '', auth = true, json = false } = {}) {
  const resolvedToken = accessToken || (auth ? getStoredAccessToken() : '')
  return {
    ...(json ? { 'Content-Type': 'application/json' } : {}),
    ...headers,
    ...(resolvedToken ? { Authorization: `Bearer ${resolvedToken}` } : {})
  }
}

async function parsePayload(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

function resolveErrorMessage(payload, fallback) {
  const detail = payload?.detail
  if (typeof detail === 'string' && detail.trim()) {
    return detail
  }
  if (detail && typeof detail === 'object') {
    if (typeof detail.message === 'string' && detail.message.trim()) {
      return detail.message
    }
    if (typeof detail.detail === 'string' && detail.detail.trim()) {
      return detail.detail
    }
  }
  if (typeof payload?.message === 'string' && payload.message.trim()) {
    return payload.message
  }
  return fallback
}

async function executeRequest(url, options) {
  const response = await fetch(url, options)
  const payload = await parsePayload(response)
  return { response, payload }
}

function buildNetworkError(defaultErrorMessage, cause) {
  const error = new Error(defaultErrorMessage)
  error.cause = cause
  error.isNetworkError = true
  return error
}

function buildRequestUrl(path, query) {
  const search = query ? new URLSearchParams(query).toString() : ''
  return `${AGENT_BASE_URL}${path}${search ? `?${search}` : ''}`
}

function createResolvedBody({ body, data, json }) {
  if (body !== undefined) return body
  if (data !== undefined) {
    return json ? JSON.stringify(data) : data
  }
  return undefined
}

function buildRequestError({ response, payload, defaultErrorMessage }) {
  const error = new Error(resolveErrorMessage(payload, defaultErrorMessage))
  error.status = response.status
  error.payload = payload
  error.detail = payload?.detail
  return error
}

async function requestTokenRefresh() {
  const session = readAuthSession()
  const refreshToken = session?.refreshToken || ''
  if (!session?.user || !refreshToken) {
    clearAuthSession()
    return ''
  }

  const payload = await requestJson('/api/v1/auth/refresh', {
    method: 'POST',
    data: {
      refreshToken
    },
    defaultErrorMessage: '登录状态已失效，请重新登录'
  })

  if (!payload?.accessToken) {
    clearAuthSession()
    throw new Error('刷新登录状态响应格式异常')
  }

  writeAuthSession({
    user: session.user,
    accessToken: payload.accessToken,
    refreshToken: payload?.refreshToken || refreshToken
  })
  return payload.accessToken
}

async function refreshAccessTokenIfNeeded() {
  if (!refreshPromise) {
    refreshPromise = requestTokenRefresh().finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}

export async function requestAgentJson(path, options = {}) {
  const {
    method = 'GET',
    query,
    data,
    body,
    headers,
    accessToken = '',
    auth = true,
    json = data !== undefined && body === undefined,
    defaultErrorMessage = '请求失败，请稍后重试',
    signal
  } = options

  const shouldUseAuth = Boolean(accessToken || auth)
  const url = buildRequestUrl(path, query)
  const resolvedBody = createResolvedBody({ body, data, json })

  let initialResult
  try {
    initialResult = await executeRequest(url, {
      method,
      headers: buildHeaders({ headers, accessToken, auth, json }),
      body: resolvedBody,
      signal
    })
  } catch (error) {
    throw buildNetworkError(defaultErrorMessage, error)
  }

  if (initialResult.response.status === 401 && shouldUseAuth) {
    try {
      const nextAccessToken = await refreshAccessTokenIfNeeded()
      if (nextAccessToken) {
        let retryResult
        try {
          retryResult = await executeRequest(url, {
            method,
            headers: buildHeaders({
              headers,
              accessToken: nextAccessToken,
              auth: true,
              json
            }),
            body: resolvedBody,
            signal
          })
        } catch (error) {
          throw buildNetworkError(defaultErrorMessage, error)
        }

        if (retryResult.response.ok) {
          return retryResult.payload
        }

        if (retryResult.response.status === 401) {
          clearAuthSession()
        }
        throw buildRequestError({
          response: retryResult.response,
          payload: retryResult.payload,
          defaultErrorMessage
        })
      }
    } catch (refreshError) {
      if (refreshError instanceof Error && refreshError.message) {
        const error = new Error(refreshError.message)
        error.status = 401
        throw error
      }
      clearAuthSession()
    }
  }

  if (!initialResult.response.ok) {
    if (initialResult.response.status === 401 && shouldUseAuth) {
      clearAuthSession()
    }
    throw buildRequestError({
      response: initialResult.response,
      payload: initialResult.payload,
      defaultErrorMessage
    })
  }

  return initialResult.payload
}

export async function createAgentHomeThread() {
  const payload = await requestAgentJson('/api/v1/threads', {
    method: 'POST',
    data: {
      kind: 'home',
      client: 'web'
    },
    defaultErrorMessage: '创建工作台线程失败，请稍后重试'
  })

  return {
    id: String(payload?.id || ''),
    user_id: Number(payload?.user_id || 0),
    kind: String(payload?.kind || ''),
    parent_thread_id: payload?.parent_thread_id ?? null,
    title: payload?.title ?? null,
    created_at: String(payload?.created_at || ''),
    updated_at: String(payload?.updated_at || '')
  }
}

export async function postCardAction({ cardId, actionId, payload, idempotencyKey }) {
  return requestAgentJson('/api/v1/cards/action', {
    method: 'POST',
    data: {
      card_id: String(cardId || ''),
      action_id: String(actionId || ''),
      payload: payload || {},
      idempotency_key: String(idempotencyKey || '')
    },
    defaultErrorMessage: '卡片操作失败，请稍后重试'
  })
}

export async function postOnboardingSkipToPlan() {
  return requestAgentJson('/api/v1/onboarding/skip-to-plan', {
    method: 'POST',
    data: {},
    defaultErrorMessage: '跳过失败，请稍后重试'
  })
}

export async function postSnippetQuestion(payload, options = {}) {
  return requestAgentJson('/api/v1/agent/snippet-question', {
    method: 'POST',
    data: {
      ...(payload?.thread_id ? { thread_id: String(payload.thread_id) } : {}),
      card_id: String(payload?.card_id || ''),
      card_type: String(payload?.card_type || ''),
      selection_text: String(payload?.selection_text || ''),
      surrounding_text: String(payload?.surrounding_text || ''),
      ...(String(payload?.question || '').trim() ? { question: String(payload.question) } : {})
    },
    signal: options.signal,
    defaultErrorMessage: '划选问 AI 失败，请稍后重试'
  })
}

export function buildAgentThreadStreamUrl(threadId) {
  const normalizedThreadId = String(threadId || '').trim()
  return `${AGENT_BASE_URL}/api/v1/threads/${encodeURIComponent(normalizedThreadId)}/stream`
}

export function getAgentBaseUrl() {
  return AGENT_BASE_URL
}
