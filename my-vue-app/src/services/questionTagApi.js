const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const AUTH_STORAGE_KEY = 'auth.session.v1'

function getAccessToken() {
  try {
    const raw = sessionStorage.getItem(AUTH_STORAGE_KEY)
    if (!raw) return ''
    const parsed = JSON.parse(raw)
    return parsed?.accessToken || ''
  } catch {
    return ''
  }
}

function withAuthHeaders(extraHeaders = {}) {
  const token = getAccessToken()
  return {
    ...extraHeaders,
    ...(token ? { Authorization: `Bearer ${token}` } : {})
  }
}

async function parseResponse(response) {
  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '请求失败，请稍后重试')
  }

  return payload
}

export async function fetchQuestionTags() {
  const response = await fetch(`${API_BASE_URL}/api/v1/answers/tags`, {
    headers: withAuthHeaders()
  })
  const payload = await parseResponse(response)
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function upsertQuestionTag({ year, questionId, tag }) {
  const query = new URLSearchParams({ year: String(year) })
  const response = await fetch(`${API_BASE_URL}/api/v1/answers/${questionId}/tag?${query.toString()}`, {
    method: 'PUT',
    headers: withAuthHeaders({
      'Content-Type': 'application/json'
    }),
    body: JSON.stringify({ tag })
  })
  await parseResponse(response)
}
