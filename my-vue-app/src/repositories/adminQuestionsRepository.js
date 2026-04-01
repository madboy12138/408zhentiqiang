import { requestAdminJson } from './adminApiClient'

const ADMIN_QUESTIONS_BASE_PATH = '/api/v1/admin/questions'

export function listAdminQuestions({ year = '', subject = '', keyword = '', limit = 120 } = {}, accessToken = '') {
  const query = {
    limit: String(limit)
  }
  if (year) query.year = String(year)
  if (subject) query.subject = String(subject)
  if (keyword) query.keyword = String(keyword)

  return requestAdminJson(ADMIN_QUESTIONS_BASE_PATH, {
    query,
    accessToken,
    defaultErrorMessage: '题库管理请求失败，请稍后重试'
  })
}

export function getAdminQuestionDetail(questionUid, accessToken = '') {
  return requestAdminJson(`${ADMIN_QUESTIONS_BASE_PATH}/${encodeURIComponent(questionUid)}`, {
    accessToken,
    defaultErrorMessage: '题库管理请求失败，请稍后重试'
  })
}

export function updateAdminQuestion(questionUid, payload, accessToken = '') {
  return requestAdminJson(`${ADMIN_QUESTIONS_BASE_PATH}/${encodeURIComponent(questionUid)}`, {
    method: 'PUT',
    data: payload,
    accessToken,
    defaultErrorMessage: '题库管理请求失败，请稍后重试'
  })
}
