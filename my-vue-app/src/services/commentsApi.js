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

export async function fetchComments({ questionUid = '', questionId = '' } = {}) {
  const query = new URLSearchParams()
  if (questionUid) {
    query.set('question_uid', String(questionUid))
  } else if (questionId !== '' && questionId !== null && questionId !== undefined) {
    query.set('question_id', String(questionId))
  }
  const response = await fetch(`${API_BASE_URL}/api/v1/comments?${query.toString()}`, {
    headers: withAuthHeaders()
  })
  const payload = await parseResponse(response)
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function createComment({ questionUid = '', questionId = '', content, parentId = null }) {
  const response = await fetch(`${API_BASE_URL}/api/v1/comments`, {
    method: 'POST',
    headers: withAuthHeaders({
      'Content-Type': 'application/json'
    }),
    body: JSON.stringify({
      questionUid,
      questionId,
      content,
      parentId
    })
  })
  return await parseResponse(response)
}

export async function toggleCommentLike(commentId) {
  const response = await fetch(`${API_BASE_URL}/api/v1/comments/${commentId}/like`, {
    method: 'POST',
    headers: withAuthHeaders()
  })
  return await parseResponse(response)
}

export async function deleteComment(commentId) {
  const response = await fetch(`${API_BASE_URL}/api/v1/comments/${commentId}`, {
    method: 'DELETE',
    headers: withAuthHeaders()
  })
  return await parseResponse(response)
}
