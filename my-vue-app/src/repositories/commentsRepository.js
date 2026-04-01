import { requestJson } from '../services/apiClient'

export async function fetchComments({ questionUid = '' } = {}) {
  const query = new URLSearchParams({
    question_uid: String(questionUid || '').trim()
  })

  const payload = await requestJson('/api/v1/comments', {
    query,
    auth: true
  })

  return Array.isArray(payload?.items) ? payload.items : []
}

export async function createComment({ questionUid = '', content, parentId = null }) {
  return await requestJson('/api/v1/comments', {
    method: 'POST',
    auth: true,
    data: {
      questionUid,
      content,
      parentId
    }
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
