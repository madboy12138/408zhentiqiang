import { readAdminAuthSession } from '../adapters/adminAuthSessionStorage'
import { setPendingAdminAuthRedirect } from './adminAuthRedirect'

export function hasAdminSession() {
  return Boolean(readAdminAuthSession()?.accessToken)
}

export function resolveAdminEntryPath() {
  return hasAdminSession() ? '/admin/authoring' : '/admin/login'
}

export function resolveAdminNavMode(route) {
  if (route?.name === 'admin-guides') return 'guides'
  if (route?.name === 'admin-questions') return 'questions'
  return 'authoring'
}

export function handleAdminAuthGuard(to) {
  if (to.meta?.guestOnlyAdmin && hasAdminSession()) {
    return '/admin/authoring'
  }

  if (!to.meta?.requiresAdminAuth) {
    return true
  }

  if (hasAdminSession()) {
    return true
  }

  setPendingAdminAuthRedirect(to.fullPath)
  return '/admin/login'
}
