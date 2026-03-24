import { requestJson } from '../services/apiClient'

export async function fetchAnswerSubmissions({ year } = {}) {
  const payload = await requestJson('/api/v1/answers/submissions', {
    auth: true,
    query: year ? { year: String(year) } : undefined,
    defaultErrorMessage: '获取作答记录失败，请稍后重试'
  })
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function submitAnswerRecord({ year, questionId, questionUid = '', selectedOption = '', subjectiveAnswer = '' }) {
  return await requestJson('/api/v1/answers/submit', {
    method: 'POST',
    auth: true,
    data: {
      year,
      question_id: questionId,
      question_uid: questionUid,
      selected_option: selectedOption,
      subjective_answer: subjectiveAnswer
    },
    defaultErrorMessage: '提交答案失败，请稍后重试'
  })
}
