import { normalizeBaseUrl } from '@zhentiqiang/frontend-shared/api-base-url'

const DEFAULT_AGENT_BASE_URL = 'http://127.0.0.1:8100'

export function createAgentBaseUrlResolver({ env = import.meta.env, fallbackBaseUrl = DEFAULT_AGENT_BASE_URL } = {}) {
  return function resolveConfiguredAgentBaseUrl() {
    return normalizeBaseUrl(env.VITE_AGENT_BASE_URL) || normalizeBaseUrl(fallbackBaseUrl)
  }
}

export function resolveAgentBaseUrl() {
  return createAgentBaseUrlResolver()()
}
