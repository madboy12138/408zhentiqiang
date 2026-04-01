import { requestJson } from '../services/apiClient'

export async function fetchWrongBook() {
  const payload = await requestJson('/api/v1/wrong-book', {
    auth: true
  })
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function addWrongBookItem({ questionUid = '', count }) {
  const normalizedUid = String(questionUid || '').trim()
  await requestJson(`/api/v1/wrong-book/${encodeURIComponent(normalizedUid)}`, {
    method: 'POST',
    auth: true,
    query: {
      count: String(Math.max(1, Number(count) || 1))
    }
  })
}

export async function removeWrongBookItem({ questionUid = '' }) {
  const normalizedUid = String(questionUid || '').trim()
  await requestJson(`/api/v1/wrong-book/${encodeURIComponent(normalizedUid)}`, {
    method: 'DELETE',
    auth: true
  })
}
