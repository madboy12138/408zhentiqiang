import { requestJson } from './apiClient'

export async function fetchQuestionYears() {
  const payload = await requestJson('/api/v1/questions/years', {
    defaultErrorMessage: '获取年份失败，请稍后重试'
  })

  const years = Array.isArray(payload?.years) ? payload.years : []
  return years
    .map((item) => Number(item))
    .filter((item) => Number.isFinite(item) && item > 0)
    .sort((a, b) => b - a)
}

function normalizeQuestion(item) {
  return {
    dbId: Number(item?.dbId ?? item?.id ?? 0),
    questionUid: item?.questionUid || '',
    questionNo: Number(item?.questionId ?? item?.id ?? 0),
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
  const payload = await requestJson('/api/v1/questions', {
    query: { year: String(year), limit: '1000' },
    defaultErrorMessage: '获取题库失败，请稍后重试'
  })

  const rawItems = Array.isArray(payload?.items) ? payload.items : []
  return rawItems
    .map(normalizeQuestion)
    .filter((item) => Number.isFinite(item.id) && item.id > 0)
    .sort((a, b) => a.id - b.id)
}
