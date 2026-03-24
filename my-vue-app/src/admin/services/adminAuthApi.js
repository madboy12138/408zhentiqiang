const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

async function request(path, { method = 'GET', payload, accessToken } = {}) {
  const headers = {}
  const options = { method, headers }

  if (payload !== undefined) {
    headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(payload)
  }

  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`
  }

  const response = await fetch(`${API_BASE_URL}/api/v1/admin/auth${path}`, options)

  let data = null
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    // 壳层依赖 status 区分鉴权过期与普通失败，这里统一包装错误对象。
    const error = new Error(data?.detail || data?.message || '管理台登录失败，请稍后重试')
    error.status = response.status
    throw error
  }

  return data
}

export async function loginAdmin({ account, password }) {
  const payload = await request('/login', {
    method: 'POST',
    payload: { account, password }
  })

  // 登录成功后必须同时拿到令牌与管理员资料，避免外层拼装不完整会话。
  if (!payload?.accessToken || !payload?.user) {
    throw new Error('管理员登录响应格式异常')
  }

  return {
    accessToken: payload.accessToken,
    user: payload.user
  }
}

export async function fetchAdminProfile(accessToken) {
  const payload = await request('/me', { accessToken })
  if (!payload?.user) {
    throw new Error('管理员信息响应格式异常')
  }
  return payload.user
}
