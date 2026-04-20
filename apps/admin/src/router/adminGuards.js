import { readAdminAuthSession } from '../adapters/adminAuthSessionStorage'
import { clearPendingAdminAuthRedirect, setPendingAdminAuthRedirect } from './adminAuthRedirect'
import {
  ADMIN_AUTHORING_PATH,
  ADMIN_AUTHORING_ROUTE_NAME,
  ADMIN_GUIDES_PATH,
  ADMIN_GUIDES_ROUTE_NAME,
  ADMIN_LOGIN_PATH,
  isRecoverableAdminPath
} from './adminRoutePaths'

export function hasAdminSession() {
  return Boolean(readAdminAuthSession()?.accessToken)
}

export function resolveAdminEntryPath() {
  return hasAdminSession() ? ADMIN_AUTHORING_PATH : ADMIN_LOGIN_PATH
}

export function resolveAdminNavMode(route) {
  if (route?.name === ADMIN_AUTHORING_ROUTE_NAME) return 'authoring'
  if (route?.name === ADMIN_GUIDES_ROUTE_NAME) return 'guides'
  return ''
}

export function handleAdminAuthGuard(to) {
  if (to.meta?.guestOnlyAdmin && hasAdminSession()) {
    return ADMIN_AUTHORING_PATH
  }

  if (!to.meta?.requiresAdminAuth) {
    return true
  }

  if (hasAdminSession()) {
    return true
  }

  if (isRecoverableAdminPath(to.fullPath)) {
    setPendingAdminAuthRedirect(to.fullPath)
  } else {
    clearPendingAdminAuthRedirect()
  }

  return ADMIN_LOGIN_PATH
}
