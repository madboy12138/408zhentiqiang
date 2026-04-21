import { requestJson } from '../services/apiClient'

const BASE_PATH = '/api/v1/countdown'

export async function fetchExamCountdown({ examCode }) {
  const normalizedCode = String(examCode || '').trim()
  if (!normalizedCode) {
    throw new Error('缺少考试科目代码')
  }
  return requestJson(BASE_PATH, {
    auth: true,
    query: { examCode: normalizedCode }
  })
}
