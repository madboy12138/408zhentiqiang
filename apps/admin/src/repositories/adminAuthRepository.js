import { requestAdminJson } from './adminApiClient'

const ADMIN_AUTH_BASE_PATH = '/api/v1/admin/auth'

export async function loginAdminWithPassword({ account, password }) {
  const payload = await requestAdminJson(`${ADMIN_AUTH_BASE_PATH}/login`, {
    method: 'POST',
    data: { account, password },
    defaultErrorMessage: '管理员登录失败，请稍后重试'
  })

  if (!payload?.accessToken || !payload?.user) {
    throw new Error('管理员登录响应格式异常')
  }

  return {
    accessToken: payload.accessToken,
    user: payload.user
  }
}

export async function fetchCurrentAdminProfile(accessToken) {
  const payload = await requestAdminJson(`${ADMIN_AUTH_BASE_PATH}/me`, {
    accessToken,
    defaultErrorMessage: '管理员信息读取失败，请稍后重试'
  })

  if (!payload?.user) {
    throw new Error('管理员信息响应格式异常')
  }

  return payload.user
}
