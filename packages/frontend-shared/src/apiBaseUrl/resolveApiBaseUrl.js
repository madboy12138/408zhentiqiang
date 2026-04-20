const DEFAULT_FALLBACK_BASE_URL = 'http://127.0.0.1:8000'

export function normalizeBaseUrl(rawValue = '') {
  return String(rawValue || '')
    .trim()
    .replace(/\/+$/, '')
}

export function isLoopbackHost(hostname = '') {
  return hostname === '127.0.0.1' || hostname === 'localhost' || hostname === '::1'
}

export function createApiBaseUrlResolver({
  env = {},
  windowObject = typeof window !== 'undefined' ? window : undefined,
  fallbackBaseUrl = DEFAULT_FALLBACK_BASE_URL
} = {}) {
  return function resolveConfiguredApiBaseUrl() {
    const explicitBaseUrl = normalizeBaseUrl(env.VITE_API_BASE_URL)
    const hasBrowserOrigin = Boolean(windowObject?.location?.origin)
    const browserOrigin = hasBrowserOrigin ? normalizeBaseUrl(windowObject.location.origin) : ''

    if (explicitBaseUrl) {
      return explicitBaseUrl
    }

    if (browserOrigin && (env.PROD || !isLoopbackHost(windowObject.location.hostname))) {
      return browserOrigin
    }

    return normalizeBaseUrl(fallbackBaseUrl)
  }
}

export function resolveApiBaseUrl(options = {}) {
  return createApiBaseUrlResolver(options)()
}
