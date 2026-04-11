import {
  clearAuthSession,
  readAuthSession,
  writeAuthSession
} from '../adapters/authSessionStorage'
import { resolveApiBaseUrl } from '../utils/apiBaseUrl'

// 统一封装前端 API 请求行为：鉴权头拼装、401 自动刷新、错误消息提取，
// 以及刷新成功后的会话回写都在这里完成，repository 层只关心接口语义。

const API_BASE_URL = resolveApiBaseUrl()
const REFRESH_PATH = '/api/v1/auth/refresh'

let refreshPromise = null

function getStoredAccessToken() {
  return readAuthSession()?.accessToken || ''
}

function buildHeaders({ headers = {}, accessToken = '', auth = false, json = false } = {}) {
  // 调用方显式传 token 时优先使用；否则在 auth 请求里回退到当前持久化会话。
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

async function requestTokenRefresh() {
  const session = readAuthSession()
  const refreshToken = session?.refreshToken || ''
  if (!session?.user || !refreshToken) {
    clearAuthSession()
    return ''
  }

  const { response, payload } = await executeRequest(`${API_BASE_URL}${REFRESH_PATH}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ refreshToken })
  })

  if (!response.ok || !payload?.accessToken) {
    clearAuthSession()
    throw new Error(resolveErrorMessage(payload, '登录状态已失效，请重新登录'))
  }

  // 刷新成功后立即回写 storage，让后续并发请求都能读到最新 access token。
  writeAuthSession({
    user: session.user,
    accessToken: payload.accessToken,
    refreshToken: payload?.refreshToken || refreshToken
  })
  return payload.accessToken
}

async function refreshAccessTokenIfNeeded() {
  if (!refreshPromise) {
    // 同一时刻只允许一个 refresh 请求，其他 401 请求复用同一 promise。
    refreshPromise = requestTokenRefresh().finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}

function buildRequestUrl(path, query) {
  const search = query ? new URLSearchParams(query).toString() : ''
  return `${API_BASE_URL}${path}${search ? `?${search}` : ''}`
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

export async function requestJson(path, options = {}) {
  const {
    method = 'GET',
    query,
    data,
    body,
    headers,
    accessToken = '',
    auth = false,
    json = data !== undefined && body === undefined,
    defaultErrorMessage = '请求失败，请稍后重试'
  } = options

  const shouldUseAuth = Boolean(accessToken || auth)
  const url = buildRequestUrl(path, query)
  const resolvedBody = createResolvedBody({ body, data, json })

  let initialResult
  try {
    initialResult = await executeRequest(url, {
      method,
      headers: buildHeaders({ headers, accessToken, auth, json }),
      body: resolvedBody
    })
  } catch (error) {
    throw buildNetworkError(defaultErrorMessage, error)
  }

  if (initialResult.response.status === 401 && shouldUseAuth && path !== REFRESH_PATH) {
    try {
      const nextAccessToken = await refreshAccessTokenIfNeeded()
      if (nextAccessToken) {
        // 刷新成功后只重试当前这一轮请求一次，避免错误状态下无限循环。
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
            body: resolvedBody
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
      // 刷新前就直接 401 的场景同样要清会话，避免前端继续拿旧 token 发请求。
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

export function getApiBaseUrl() {
  return API_BASE_URL
}
