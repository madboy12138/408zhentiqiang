import { requestJson } from '../services/apiClient'

export async function fetchWrongBook() {
  const payload = await requestJson('/api/v1/wrong-book', {
    auth: true
  })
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

  await requestJson(`/api/v1/wrong-book/${questionId}`, {
    method: 'POST',
    auth: true,
    query
  })
}

export async function removeWrongBookItem({ year, questionId, questionUid = '' }) {
  const query = new URLSearchParams({ year: String(year) })

  if (questionUid) {
    query.set('question_uid', String(questionUid))
  }

  await requestJson(`/api/v1/wrong-book/${questionId}`, {
    method: 'DELETE',
    auth: true,
    query
  })
}
