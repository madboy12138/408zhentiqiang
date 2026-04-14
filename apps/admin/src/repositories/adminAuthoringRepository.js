import { requestAdminJson } from './adminApiClient'

const ADMIN_AUTHORING_BASE_PATH = '/api/v1/admin/authoring'

export function searchExistingQuestions(
  { examCode = '', year = '', questionId = '', section = '', keyword = '', limit = 120 } = {},
  accessToken = ''
) {
  const query = {
    limit: String(limit)
  }
  if (examCode) query.examCode = String(examCode)
  if (year) query.year = String(year)
  if (questionId) query.questionId = String(questionId)
  if (section) query.section = String(section)
  if (keyword) query.keyword = String(keyword)

  return requestAdminJson(`${ADMIN_AUTHORING_BASE_PATH}/search`, {
    query,
    accessToken,
    defaultErrorMessage: '题目检索失败，请稍后重试'
  })
}

export function getAuthoringMetadata({ examCode = '', section = '' } = {}, accessToken = '') {
  const query = {}
  if (examCode) query.examCode = String(examCode)
  if (section) query.section = String(section)
  return requestAdminJson(`${ADMIN_AUTHORING_BASE_PATH}/metadata`, {
    query,
    accessToken,
    defaultErrorMessage: '题型元数据读取失败，请稍后重试'
  })
}

export function getExistingQuestionDraft(questionUid, accessToken = '') {
  return requestAdminJson(`${ADMIN_AUTHORING_BASE_PATH}/${encodeURIComponent(questionUid)}`, {
    accessToken,
    defaultErrorMessage: '读取题目失败，请稍后重试'
  })
}

export function previewQuestionDraft(payload, accessToken = '') {
  return requestAdminJson(`${ADMIN_AUTHORING_BASE_PATH}/preview`, {
    method: 'POST',
    data: payload,
    accessToken,
    defaultErrorMessage: '录题请求失败，请稍后重试'
  })
}

export function saveQuestionMarkdown(payload, accessToken = '') {
  return requestAdminJson(`${ADMIN_AUTHORING_BASE_PATH}/save-markdown`, {
    method: 'POST',
    data: payload,
    accessToken,
    defaultErrorMessage: '录题请求失败，请稍后重试'
  })
}

export function publishQuestionDraft(payload, accessToken = '') {
  return requestAdminJson(`${ADMIN_AUTHORING_BASE_PATH}/publish`, {
    method: 'POST',
    data: payload,
    accessToken,
    defaultErrorMessage: '录题请求失败，请稍后重试'
  })
}

export function generateGradingRubricDraft(payload, accessToken = '') {
  return requestAdminJson(`${ADMIN_AUTHORING_BASE_PATH}/generate-grading-rubric`, {
    method: 'POST',
    data: payload,
    accessToken,
    defaultErrorMessage: '评分依据生成失败，请稍后重试'
  })
}

export async function uploadQuestionImage({ examCode, year, questionId, file }, accessToken = '') {
  const body = new FormData()
  body.append('examCode', String(examCode || ''))
  body.append('year', String(year))
  body.append('questionId', String(questionId))
  body.append('file', file)

  return requestAdminJson(`${ADMIN_AUTHORING_BASE_PATH}/upload-image`, {
    method: 'POST',
    body,
    accessToken,
    defaultErrorMessage: '题图上传失败，请稍后重试'
  })
}
