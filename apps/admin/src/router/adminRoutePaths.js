export const ADMIN_LOGIN_PATH = '/login'
export const ADMIN_AUTHORING_PATH = '/authoring'
export const ADMIN_GUIDES_PATH = '/guides'

export const ADMIN_LOGIN_ROUTE_NAME = 'admin-login'
export const ADMIN_AUTHORING_ROUTE_NAME = 'admin-authoring'
export const ADMIN_GUIDES_ROUTE_NAME = 'admin-guides'
export const ADMIN_NOT_FOUND_ROUTE_NAME = 'admin-not-found'

const RECOVERABLE_ADMIN_PATHS = new Set([ADMIN_AUTHORING_PATH, ADMIN_GUIDES_PATH])

function normalizeAdminLocationPath(path) {
  const trimmedPath = String(path || '').trim()
  if (!trimmedPath) return ''

  const [pathname] = trimmedPath.split(/[?#]/, 1)
  return pathname || ''
}

export function isRecoverableAdminPath(path) {
  return RECOVERABLE_ADMIN_PATHS.has(normalizeAdminLocationPath(path))
}

export function resolveAdminPostLoginPath(path) {
  const nextPath = String(path || '').trim()
  return isRecoverableAdminPath(nextPath) ? nextPath : ADMIN_AUTHORING_PATH
}
