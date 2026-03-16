const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function loginWithPassword({ account, password }) {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ account, password })
  })

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '登录失败，请稍后重试')
  }

  if (!payload?.accessToken || !payload?.user) {
    throw new Error('登录响应格式异常')
  }

  return {
    accessToken: payload.accessToken,
    user: payload.user
  }
}

export async function registerWithPassword({ account, password, name }) {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ account, password, name })
  })

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '注册失败，请稍后重试')
  }

  if (!payload?.accessToken || !payload?.user) {
    throw new Error('注册响应格式异常')
  }

  return {
    accessToken: payload.accessToken,
    user: payload.user
  }
}

export async function requestPasswordResetCode({ account }) {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/request-reset-code`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ account })
  })

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '获取验证码失败，请稍后重试')
  }

  return {
    message: payload?.message || '验证码已发送',
    devCode: payload?.devCode || '',
    expiresInSeconds: payload?.expiresInSeconds || 0
  }
}

export async function resetPasswordWithCode({ account, code, newPassword }) {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/reset-password`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ account, code, new_password: newPassword })
  })

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '重置密码失败，请稍后重试')
  }

  return {
    message: payload?.message || '密码重置成功'
  }
}

export async function updateUserProfile({ name, avatar, accessToken }) {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/profile`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${accessToken}`
    },
    body: JSON.stringify({ name, avatar })
  })

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '更新个人资料失败，请稍后重试')
  }

  if (!payload?.user) {
    throw new Error('个人资料更新响应格式异常')
  }

  return {
    message: payload?.message || '个人资料已更新',
    user: payload.user
  }
}

export async function uploadUserAvatarImage({ file, accessToken }) {
  const formData = new FormData()
  formData.append('file', file)

  const response = await fetch(`${API_BASE_URL}/api/v1/auth/profile/avatar/upload`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${accessToken}`
    },
    body: formData
  })

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '上传头像失败，请稍后重试')
  }

  if (!payload?.user) {
    throw new Error('头像上传响应格式异常')
  }

  return {
    message: payload?.message || '头像已上传',
    user: payload.user
  }
}

export async function deleteCurrentAccount({ password, accessToken }) {
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/account/delete`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${accessToken}`
    },
    body: JSON.stringify({ password })
  })

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    throw new Error(payload?.detail || payload?.message || '注销账号失败，请稍后重试')
  }

  return {
    message: payload?.message || '账号已注销'
  }
}
