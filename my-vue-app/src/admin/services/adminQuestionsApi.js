const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

// 管理端题库管理 API 边界，负责列表、详情和更新请求。
// 与通用 apiClient 分开维护，是因为这里的路由前缀和错误文案都偏管理端语义。

async function request(path, { method = 'GET', payload, query, accessToken } = {}) {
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

  const response = await fetch(`${API_BASE_URL}/api/v1/admin/questions${path}${search}`, options)

  let data = null
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const error = new Error(data?.detail || data?.message || '题库管理请求失败，请稍后重试')
    error.status = response.status
    throw error
  }

  return data
}

export function listAdminQuestions({ year = '', subject = '', keyword = '', limit = 120 } = {}, accessToken = '') {
  // 只携带有值的筛选项，避免把空字符串也当作查询条件传给后端。
  const query = {
    limit: String(limit)
  }
  if (year) query.year = String(year)
  if (subject) query.subject = String(subject)
  if (keyword) query.keyword = String(keyword)
  return request('', { method: 'GET', query, accessToken })
}

export function getAdminQuestionDetail(questionUid, accessToken = '') {
  return request(`/${encodeURIComponent(questionUid)}`, {
    method: 'GET',
    accessToken
  })
}

export function updateAdminQuestion(questionUid, payload, accessToken = '') {
  return request(`/${encodeURIComponent(questionUid)}`, {
    method: 'PUT',
    payload,
    accessToken
  })
}
