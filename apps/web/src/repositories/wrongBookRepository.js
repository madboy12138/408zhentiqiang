import { requestJson } from '../services/apiClient'

export async function fetchWrongBook(examCode) {
  const payload = await requestJson('/api/v1/wrong-book', {
    auth: true,
    query: examCode ? { examCode: String(examCode || '').trim() } : undefined
  })
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function addWrongBookItem({ examCode = '', questionUid = '', count }) {
  const normalizedUid = String(questionUid || '').trim()
  const query = {
    count: String(Math.max(1, Number(count) || 1))
  }
  if (examCode) {
    query.examCode = String(examCode || '').trim()
  }
  await requestJson(`/api/v1/wrong-book/${encodeURIComponent(normalizedUid)}`, {
    method: 'POST',
    auth: true,
    query
  })
}

export async function removeWrongBookItem({ examCode = '', questionUid = '' }) {
  const normalizedUid = String(questionUid || '').trim()
  await requestJson(`/api/v1/wrong-book/${encodeURIComponent(normalizedUid)}`, {
    method: 'DELETE',
    auth: true,
    query: examCode ? { examCode: String(examCode || '').trim() } : undefined
  })
}
