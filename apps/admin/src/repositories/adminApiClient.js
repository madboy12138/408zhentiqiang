import { createApiBaseUrlResolver } from '@408zhentiqiang/frontend-shared/api-base-url'

export const resolveAdminApiBaseUrl = createApiBaseUrlResolver({ env: import.meta.env })

function buildRequestUrl(path, query) {
  const search = query ? new URLSearchParams(query).toString() : ''
  return `${resolveAdminApiBaseUrl()}${path}${search ? `?${search}` : ''}`
}

function buildHeaders({ headers = {}, accessToken = '', json = false } = {}) {
  return {
    ...(json ? { 'Content-Type': 'application/json' } : {}),
    ...headers,
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {})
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
  if (typeof payload?.message === 'string' && payload.message.trim()) {
    return payload.message
  }
  return fallback
}

function buildRequestError({ response, payload, defaultErrorMessage }) {
  const error = new Error(resolveErrorMessage(payload, defaultErrorMessage))
  error.status = response.status
  error.payload = payload
  error.detail = payload?.detail
  return error
}

export async function requestAdminJson(path, options = {}) {
  const {
    method = 'GET',
    query,
    data,
    body,
    headers,
    accessToken = '',
    json = data !== undefined && body === undefined,
    defaultErrorMessage = '管理端请求失败，请稍后重试'
  } = options

  const response = await fetch(buildRequestUrl(path, query), {
    method,
    headers: buildHeaders({ headers, accessToken, json }),
    body: body !== undefined ? body : json ? JSON.stringify(data) : data
  })
  const payload = await parsePayload(response)

  if (!response.ok) {
    throw buildRequestError({
      response,
      payload,
      defaultErrorMessage
    })
  }

  return payload
}
