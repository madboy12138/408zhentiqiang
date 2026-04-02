import { ref } from 'vue'

const pendingAdminRoutePath = ref('')

export function setPendingAdminAuthRedirect(path) {
  pendingAdminRoutePath.value = String(path || '').trim()
}

export function consumePendingAdminAuthRedirect() {
  const nextPath = pendingAdminRoutePath.value
  pendingAdminRoutePath.value = ''
  return nextPath
}

export function clearPendingAdminAuthRedirect() {
  pendingAdminRoutePath.value = ''
}

export function getPendingAdminAuthRedirect() {
  return pendingAdminRoutePath.value
}
