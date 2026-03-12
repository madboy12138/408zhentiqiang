const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function fetchQuestionYears() {
  const response = await fetch(`${API_BASE_URL}/api/v1/questions/years`)

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '获取年份失败，请稍后重试')
  }

  const years = Array.isArray(payload?.years) ? payload.years : []
  return years
    .map((item) => Number(item))
    .filter((item) => Number.isFinite(item) && item > 0)
    .sort((a, b) => b - a)
}

function normalizeQuestion(item) {
  return {
    id: Number(item?.questionId ?? item?.id ?? 0),
    year: Number(item?.year ?? 0),
    type: item?.type || 'choice',
    subject: item?.subject || 'ds',
    title: item?.title || '',
    stem: item?.stem || '',
    analysis: item?.analysis || '',
    pointIds: Array.isArray(item?.pointIds) ? item.pointIds : [],
    options: Array.isArray(item?.options) ? item.options : [],
    answer: item?.answer || '',
    subQuestions: Array.isArray(item?.subQuestions) ? item.subQuestions : []
  }
}

export async function fetchQuestionsByYear(year) {
  const query = new URLSearchParams({ year: String(year), limit: '1000' })
  const response = await fetch(`${API_BASE_URL}/api/v1/questions?${query.toString()}`)

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '获取题库失败，请稍后重试')
  }

  const rawItems = Array.isArray(payload?.items) ? payload.items : []
  return rawItems
    .map(normalizeQuestion)
    .filter((item) => Number.isFinite(item.id) && item.id > 0)
    .sort((a, b) => a.id - b.id)
}
