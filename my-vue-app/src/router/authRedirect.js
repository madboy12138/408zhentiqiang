import { ref } from 'vue'

const pendingRoutePath = ref('')

export function setPendingAuthRedirect(path) {
  pendingRoutePath.value = String(path || '').trim()
}

export function consumePendingAuthRedirect() {
  const nextPath = pendingRoutePath.value
  pendingRoutePath.value = ''
  return nextPath
}

export function clearPendingAuthRedirect() {
  pendingRoutePath.value = ''
}

export function getPendingAuthRedirect() {
  return pendingRoutePath.value
}
