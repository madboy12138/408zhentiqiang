import { requestJson } from '../services/apiClient'
import { compareQuestionById, normalizeQuestionList } from '../normalizers/questionNormalizer'

export async function fetchQuestionYears() {
  const payload = await requestJson('/api/v1/questions/years', {
    defaultErrorMessage: '获取年份失败，请稍后重试'
  })

  return (Array.isArray(payload?.years) ? payload.years : [])
    .map((item) => Number(item))
    .filter((item) => Number.isFinite(item) && item > 0)
    .sort((left, right) => right - left)
}

export async function fetchQuestionsByYear(year) {
  const payload = await requestJson('/api/v1/questions', {
    query: { year: String(year), limit: '1000' },
    defaultErrorMessage: '获取题库失败，请稍后重试'
  })

  return normalizeQuestionList(payload?.items).sort(compareQuestionById)
}
