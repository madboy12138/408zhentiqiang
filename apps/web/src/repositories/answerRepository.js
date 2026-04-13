import { requestJson } from '../services/apiClient'

export async function fetchAnswerSubmissions({ examCode = '', year } = {}) {
  const query = {
    ...(examCode ? { examCode: String(examCode || '').trim() } : {}),
    ...(year ? { year: String(year) } : {})
  }
  const payload = await requestJson('/api/v1/answers/submissions', {
    auth: true,
    query: Object.keys(query).length ? query : undefined,
    defaultErrorMessage: '获取作答记录失败，请稍后重试'
  })
  return Array.isArray(payload?.items) ? payload.items : []
}

export async function submitAnswerRecord({
  examCode = '',
  questionUid = '',
  selectedOption = '',
  subjectiveAnswer = ''
}) {
  const data = {
    ...(examCode ? { examCode: String(examCode || '').trim() } : {}),
    questionUid,
    selectedOption,
    subjectiveAnswer
  }
  return await requestJson('/api/v1/answers/submit', {
    method: 'POST',
    auth: true,
    data,
    defaultErrorMessage: '提交答案失败，请稍后重试'
  })
}
