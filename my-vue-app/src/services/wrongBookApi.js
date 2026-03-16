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
    const error = new Error(payload?.detail || payload?.message || '请求失败，请稍后重试')
    error.status = response.status
    throw error
  }

  return payload
}

export async function fetchWrongBook() {
  const response = await fetch(`${API_BASE_URL}/api/v1/wrong-book`, {
    headers: withAuthHeaders()
  })
  const payload = await parseResponse(response)
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function addWrongBookItem({ year, questionId, questionUid = '', count }) {
  const query = new URLSearchParams({
    year: String(year),
    count: String(Math.max(1, Number(count) || 1))
  })
  if (questionUid) {
    query.set('question_uid', String(questionUid))
  }
  const response = await fetch(`${API_BASE_URL}/api/v1/wrong-book/${questionId}?${query.toString()}`, {
    method: 'POST',
    headers: withAuthHeaders()
  })
  await parseResponse(response)
}

export async function removeWrongBookItem({ year, questionId, questionUid = '' }) {
  const query = new URLSearchParams({ year: String(year) })
  if (questionUid) {
    query.set('question_uid', String(questionUid))
  }
  const response = await fetch(`${API_BASE_URL}/api/v1/wrong-book/${questionId}?${query.toString()}`, {
    method: 'DELETE',
    headers: withAuthHeaders()
  })
  await parseResponse(response)
}
