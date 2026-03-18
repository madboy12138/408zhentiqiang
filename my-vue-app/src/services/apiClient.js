const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const AUTH_STORAGE_KEY = 'auth.session.v1'

function getStoredAccessToken() {
  try {
    const raw = sessionStorage.getItem(AUTH_STORAGE_KEY)
    if (!raw) return ''
    const parsed = JSON.parse(raw)
    return parsed?.accessToken || ''
  } catch {
    return ''
  }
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

export async function requestJson(path, options = {}) {
  const {
    method = 'GET',
    query,
    data,
    headers,
    accessToken = '',
    auth = false,
    json = data !== undefined,
    defaultErrorMessage = '请求失败，请稍后重试'
  } = options

  const search = query ? new URLSearchParams(query).toString() : ''
  const url = `${API_BASE_URL}${path}${search ? `?${search}` : ''}`
  const response = await fetch(url, {
    method,
    headers: buildHeaders({ headers, accessToken, auth, json }),
    body: data !== undefined ? JSON.stringify(data) : undefined
  })

  const payload = await parsePayload(response)
  if (!response.ok) {
    const error = new Error(resolveErrorMessage(payload, defaultErrorMessage))
    error.status = response.status
    error.payload = payload
    error.detail = payload?.detail
    throw error
  }

  return payload
}
