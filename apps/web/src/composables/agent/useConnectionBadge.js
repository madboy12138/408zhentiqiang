import { computed, unref } from 'vue'

const STATUS_LABELS = {
  connected: '已连接',
  connecting: '连接中',
  disconnected: '已断开',
  error: '连接错误',
  idle: '空闲',
  reconnecting: '重连中'
}

const STATUS_TONES = {
  connected: 'success',
  connecting: 'warning',
  disconnected: 'muted',
  error: 'danger',
  idle: 'muted',
  reconnecting: 'warning'
}

export function useConnectionBadge(status, options = {}) {
  const {
    detail,
    isLoggedIn,
    activeFallback = '',
    unauthenticatedFallback = '未登录'
  } = options

  const label = computed(() => STATUS_LABELS[unref(status)] || '空闲')
  const tone = computed(() => STATUS_TONES[unref(status)] || 'muted')
  const detailText = computed(() => {
    const explicit = String(unref(detail) || '').trim()
    if (explicit) return explicit
    return unref(isLoggedIn) ? String(unref(activeFallback) || '') : String(unref(unauthenticatedFallback) || '')
  })

  return { label, tone, detail: detailText }
}
