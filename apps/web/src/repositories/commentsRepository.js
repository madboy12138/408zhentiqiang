import { requestJson } from '../services/apiClient'

export async function fetchComments({ examCode = '', questionUid = '' } = {}) {
  const query = new URLSearchParams()
  if (examCode) {
    query.set('examCode', String(examCode || '').trim())
  }
  query.set('questionUid', String(questionUid || '').trim())

  const payload = await requestJson('/api/v1/comments', {
    query,
    auth: true
  })

  return Array.isArray(payload?.items) ? payload.items : []
}

export async function createComment({ examCode = '', questionUid = '', content, parentId = null }) {
  const data = {
    ...(examCode ? { examCode: String(examCode || '').trim() } : {}),
    questionUid,
    content,
    parentId
  }
  return await requestJson('/api/v1/comments', {
    method: 'POST',
    auth: true,
    data
  })
}

export async function toggleCommentLike(commentId) {
  return await requestJson(`/api/v1/comments/${commentId}/like`, {
    method: 'POST',
    auth: true
  })
}

export async function deleteComment(commentId) {
  return await requestJson(`/api/v1/comments/${commentId}`, {
    method: 'DELETE',
    auth: true
  })
}
