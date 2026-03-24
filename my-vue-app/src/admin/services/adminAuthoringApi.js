const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

// 管理端录题 API 边界：只负责请求拼装与错误归一，工作流控制放在上层 composable。

async function request(path, { method = 'POST', payload, query, accessToken } = {}) {
  const search = query ? `?${new URLSearchParams(query).toString()}` : ''
  const headers = {}
  const options = { method, headers }

  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`
  }

  if (payload !== undefined) {
    headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(payload)
  }

  const response = await fetch(`${API_BASE_URL}/api/v1/admin/authoring${path}${search}`, options)

  let data = null
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const error = new Error(data?.detail || data?.message || '录题请求失败，请稍后重试')
    error.status = response.status
    throw error
  }

  return data
}

export function previewQuestionDraft(payload, accessToken = '') {
  return request('/preview', { payload, accessToken })
}

export function saveQuestionMarkdown(payload, accessToken = '') {
  return request('/save-markdown', { payload, accessToken })
}

export function publishQuestionDraft(payload, accessToken = '') {
  return request('/publish', { payload, accessToken })
}

export function loadExistingQuestionDraft({ year, questionId }, accessToken = '') {
  return request('/load', {
    method: 'GET',
    accessToken,
    query: {
      year: String(year),
      question_id: String(questionId)
    }
  })
}

export async function uploadQuestionImage({ year, questionId, file }, accessToken = '') {
  const headers = {}
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`
  }

  // 图片上传必须走 FormData，避免二进制内容再经过 JSON 编码。
  const body = new FormData()
  body.append('year', String(year))
  body.append('questionId', String(questionId))
  body.append('file', file)

  const response = await fetch(`${API_BASE_URL}/api/v1/admin/authoring/upload-image`, {
    method: 'POST',
    headers,
    body
  })

  let data = null
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const error = new Error(data?.detail || data?.message || '题图上传失败，请稍后重试')
    error.status = response.status
    throw error
  }

  return data
}
