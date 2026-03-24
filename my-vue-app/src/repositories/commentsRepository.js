import { requestJson } from '../services/apiClient'

export async function fetchComments({ questionUid = '', questionId = '' } = {}) {
  const query = new URLSearchParams()

  if (questionUid) {
    query.set('question_uid', String(questionUid))
  } else if (questionId !== '' && questionId !== null && questionId !== undefined) {
    query.set('question_id', String(questionId))
  }

  const payload = await requestJson('/api/v1/comments', {
    query,
    auth: true
  })

  return Array.isArray(payload?.items) ? payload.items : []
}

export async function createComment({ questionUid = '', questionId = '', content, parentId = null }) {
  return await requestJson('/api/v1/comments', {
    method: 'POST',
    auth: true,
    data: {
      questionUid,
      questionId,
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
