function normalizeBaseUrl(rawValue = '') {
  return String(rawValue || '')
    .trim()
    .replace(/\/+$/, '')
}

function isLoopbackHost(hostname = '') {
  return hostname === '127.0.0.1' || hostname === 'localhost' || hostname === '::1'
}

export function resolveApiBaseUrl() {
  const explicitBaseUrl = normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL)
  const hasBrowserOrigin = typeof window !== 'undefined' && window.location?.origin
  const browserOrigin = hasBrowserOrigin ? normalizeBaseUrl(window.location.origin) : ''

  // 生产模式或公网访问时，优先走当前站点同源地址。
  // 这样构建产物即使在构建机上继承了 localhost 变量，对外访问时也不会回打用户自己的 127.0.0.1。
  if (browserOrigin && (import.meta.env.PROD || !isLoopbackHost(window.location.hostname))) {
    return browserOrigin
  }

  if (explicitBaseUrl) {
    return explicitBaseUrl
  }

  return 'http://127.0.0.1:8000'
}
