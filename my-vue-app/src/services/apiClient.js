import {
  clearAuthSession,
  readAuthSession,
  writeAuthSession
} from '../adapters/authSessionStorage'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const REFRESH_PATH = '/api/v1/auth/refresh'

let refreshPromise = null

function getStoredAccessToken() {
  return readAuthSession()?.accessToken || ''
}

function buildHeaders({ headers = {}, accessToken = '', auth = false, json = false } = {}) {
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

  const initialResult = await executeRequest(url, {
    method,
    headers: buildHeaders({ headers, accessToken, auth, json }),
    body: resolvedBody
  })

  if (initialResult.response.status === 401 && shouldUseAuth && path !== REFRESH_PATH) {
    try {
      const nextAccessToken = await refreshAccessTokenIfNeeded()
      if (nextAccessToken) {
        const retryResult = await executeRequest(url, {
          method,
          headers: buildHeaders({
            headers,
            accessToken: nextAccessToken,
            auth: true,
            json
          }),
          body: resolvedBody
        })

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
