import { requestJson } from './apiClient'

export async function fetchQuestionTags() {
  const payload = await requestJson('/api/v1/answers/tags', {
    auth: true,
    defaultErrorMessage: '请求失败，请稍后重试'
  })
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function upsertQuestionTag({ year, questionId, tag }) {
  await requestJson(`/api/v1/answers/${questionId}/tag`, {
    method: 'PUT',
    auth: true,
    query: { year: String(year) },
    data: { tag },
    defaultErrorMessage: '请求失败，请稍后重试'
  })
}

export async function fetchAnswerSubmissions({ year } = {}) {
  const payload = await requestJson('/api/v1/answers/submissions', {
    auth: true,
    query: year ? { year: String(year) } : undefined,
    defaultErrorMessage: '获取作答记录失败，请稍后重试'
  })
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function submitAnswerRecord({ year, questionId, selectedOption = '', subjectiveAnswer = '' }) {
  return await requestJson('/api/v1/answers/submit', {
    method: 'POST',
    auth: true,
    data: {
      year,
      question_id: questionId,
      selected_option: selectedOption,
      subjective_answer: subjectiveAnswer
    },
    defaultErrorMessage: '提交答案失败，请稍后重试'
  })
}
