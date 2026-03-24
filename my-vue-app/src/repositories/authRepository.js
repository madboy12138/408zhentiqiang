import { requestJson } from '../services/apiClient'

function normalizeAuthPayload(payload, fallbackMessage) {
  if (!payload?.accessToken || !payload?.user) {
    throw new Error(fallbackMessage)
  }

  return {
    accessToken: payload.accessToken,
    refreshToken: payload?.refreshToken || '',
    user: payload.user
  }
}

export async function loginWithPassword({ account, password }) {
  const payload = await requestJson('/api/v1/auth/login', {
    method: 'POST',
    data: { account, password },
    defaultErrorMessage: '登录失败，请稍后重试'
  })

  return normalizeAuthPayload(payload, '登录响应格式异常')
}

export async function registerWithPassword({ account, password, name }) {
  const payload = await requestJson('/api/v1/auth/register', {
    method: 'POST',
    data: { account, password, name },
    defaultErrorMessage: '注册失败，请稍后重试'
  })

  return normalizeAuthPayload(payload, '注册响应格式异常')
}

export async function requestPasswordResetCode({ account }) {
  const payload = await requestJson('/api/v1/auth/request-reset-code', {
    method: 'POST',
    data: { account },
    defaultErrorMessage: '获取验证码失败，请稍后重试'
  })

  return {
    message: payload?.message || '验证码已发送',
    devCode: payload?.devCode || '',
    expiresInSeconds: Number(payload?.expiresInSeconds ?? 0)
  }
}

export async function refreshAuthSession({ refreshToken }) {
  const payload = await requestJson('/api/v1/auth/refresh', {
    method: 'POST',
    data: refreshToken ? { refreshToken } : {},
    defaultErrorMessage: '登录状态已失效，请重新登录'
  })

  if (!payload?.accessToken) {
    throw new Error('刷新登录状态响应格式异常')
  }

  return {
    message: payload?.message || '登录状态已刷新',
    accessToken: payload.accessToken,
    refreshToken: payload?.refreshToken || ''
  }
}

export async function resetPasswordWithCode({ account, code, newPassword }) {
  const payload = await requestJson('/api/v1/auth/reset-password', {
    method: 'POST',
    data: {
      account,
      code,
      new_password: newPassword
    },
    defaultErrorMessage: '重置密码失败，请稍后重试'
  })

  return {
    message: payload?.message || '密码重置成功'
  }
}

export async function updateUserProfile({ name, avatar, accessToken }) {
  const payload = await requestJson('/api/v1/auth/profile', {
    method: 'PUT',
    auth: accessToken ? { accessToken } : true,
    data: { name, avatar },
    defaultErrorMessage: '更新个人资料失败，请稍后重试'
  })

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

  const payload = await requestJson('/api/v1/auth/profile/avatar/upload', {
    method: 'POST',
    auth: accessToken ? { accessToken } : true,
    body: formData,
    defaultErrorMessage: '上传头像失败，请稍后重试'
  })

  if (!payload?.user) {
    throw new Error('头像上传响应格式异常')
  }

  return {
    message: payload?.message || '头像已上传',
    user: payload.user
  }
}

export async function deleteCurrentAccount({ password, accessToken }) {
  const payload = await requestJson('/api/v1/auth/account/delete', {
    method: 'POST',
    auth: accessToken ? { accessToken } : true,
    data: { password },
    defaultErrorMessage: '注销账号失败，请稍后重试'
  })

  return {
    message: payload?.message || '账号已注销'
  }
}
