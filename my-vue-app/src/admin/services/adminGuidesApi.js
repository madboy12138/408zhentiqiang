const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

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

  const response = await fetch(`${API_BASE_URL}/api/v1/admin/guides${path}${search}`, options)

  let data = null
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const error = new Error(data?.detail || data?.message || '讲解工作台请求失败，请稍后重试')
    error.status = response.status
    throw error
  }

  return data
}

export function previewGuideDraft(payload, accessToken = '') {
  return request('/preview', { payload, accessToken })
}

export function saveGuideMarkdown(payload, accessToken = '') {
  return request('/save-markdown', { payload, accessToken })
}

export function publishGuideDraft(payload, accessToken = '') {
  return request('/publish', { payload, accessToken })
}

export function loadExistingGuideDraft({ kind, subject, chapterNumber = '', pointId = '' }, accessToken = '') {
  return request('/load', {
    method: 'GET',
    accessToken,
    query: {
      kind,
      subject,
      chapter_number: chapterNumber,
      point_id: pointId
    }
  })
}

export async function uploadGuideImage({ subject, kind, target, file }, accessToken = '') {
  const headers = {}
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`
  }

  const body = new FormData()
  body.append('subject', String(subject))
  body.append('kind', String(kind))
  body.append('target', String(target))
  body.append('file', file)

  const response = await fetch(`${API_BASE_URL}/api/v1/admin/guides/upload-image`, {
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
    const error = new Error(data?.detail || data?.message || '讲解配图上传失败，请稍后重试')
    error.status = response.status
    throw error
  }

  return data
}
