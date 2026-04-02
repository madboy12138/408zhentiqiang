import { ref } from 'vue'

// 待回跳地址是一次性消费的临时状态，用于“未登录访问受保护页 -> 登录成功后跳回原页”。
const pendingRoutePath = ref('')

export function setPendingAuthRedirect(path) {
  pendingRoutePath.value = String(path || '').trim()
}

export function consumePendingAuthRedirect() {
  // 读完即清，避免多次登录/多次 watch 重复跳回同一路径。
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
