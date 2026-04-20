import { requestAdminJson } from './adminApiClient'

const ADMIN_GUIDES_BASE_PATH = '/api/v1/admin/guides'

export function previewGuideDraft(payload, accessToken = '') {
  return requestAdminJson(`${ADMIN_GUIDES_BASE_PATH}/preview`, {
    method: 'POST',
    data: payload,
    accessToken,
    defaultErrorMessage: '讲解工作台请求失败，请稍后重试'
  })
}

export function saveGuideMarkdown(payload, accessToken = '') {
  return requestAdminJson(`${ADMIN_GUIDES_BASE_PATH}/save-markdown`, {
    method: 'POST',
    data: payload,
    accessToken,
    defaultErrorMessage: '讲解工作台请求失败，请稍后重试'
  })
}

export function publishGuideDraft(payload, accessToken = '') {
  return requestAdminJson(`${ADMIN_GUIDES_BASE_PATH}/publish`, {
    method: 'POST',
    data: payload,
    accessToken,
    defaultErrorMessage: '讲解工作台请求失败，请稍后重试'
  })
}

export function loadExistingGuideDraft({ examCode, kind, section, chapterNumber = '', pointId = '' }, accessToken = '') {
  return requestAdminJson(`${ADMIN_GUIDES_BASE_PATH}/load`, {
    query: {
      exam_code: examCode,
      kind,
      section,
      chapter_number: chapterNumber,
      point_id: pointId
    },
    accessToken,
    defaultErrorMessage: '读取讲解失败，请稍后重试'
  })
}

export async function uploadGuideImage({ examCode, section, kind, target, file }, accessToken = '') {
  const body = new FormData()
  body.append('examCode', String(examCode))
  body.append('section', String(section))
  body.append('kind', String(kind))
  body.append('target', String(target))
  body.append('file', file)

  return requestAdminJson(`${ADMIN_GUIDES_BASE_PATH}/upload-image`, {
    method: 'POST',
    body,
    accessToken,
    defaultErrorMessage: '讲解配图上传失败，请稍后重试'
  })
}
