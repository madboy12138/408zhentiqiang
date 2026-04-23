import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const scriptsDir = path.dirname(fileURLToPath(import.meta.url))

export const repoRoot = path.resolve(scriptsDir, '..')
export const artifactsDir = path.join(repoRoot, 'artifacts')
export const logsDir = path.join(artifactsDir, 'logs')
export const devRuntimeDir = path.join(artifactsDir, 'dev-runtime')

export const DEV_HOST = '127.0.0.1'
export const DEV_BACKEND_PORT = 8000
export const DEV_AGENT_PORT = 8100
export const DEV_WEB_PORT = 5173
export const DEV_ADMIN_PORT = 5174

export const DEFAULT_API_BASE_URL = `http://${DEV_HOST}:${DEV_BACKEND_PORT}`
export const DEFAULT_AGENT_BASE_URL = `http://${DEV_HOST}:${DEV_AGENT_PORT}`
export const DEV_AGENT_FRONTEND_URL = `http://${DEV_HOST}:${DEV_WEB_PORT}/agent`
export const DEV_BACKEND_HEALTH_URL = `${DEFAULT_API_BASE_URL}/api/v1/health`
export const DEV_AGENT_HEALTH_URL = `${DEFAULT_AGENT_BASE_URL}/api/v1/healthz`

export const DEV_SERVICES = [
  {
    key: 'api',
    type: 'backend',
    label: 'API 后端',
    port: DEV_BACKEND_PORT,
    url: DEFAULT_API_BASE_URL,
    healthUrl: DEV_BACKEND_HEALTH_URL,
    workspacePath: 'apps/api'
  },
  {
    key: 'agent',
    type: 'backend',
    label: 'Agent 后端',
    port: DEV_AGENT_PORT,
    url: DEFAULT_AGENT_BASE_URL,
    healthUrl: DEV_AGENT_HEALTH_URL,
    workspacePath: 'apps/agent'
  },
  {
    key: 'web',
    type: 'frontend',
    label: '学习端',
    port: DEV_WEB_PORT,
    url: `http://${DEV_HOST}:${DEV_WEB_PORT}/`,
    workspacePath: 'apps/web'
  },
  {
    key: 'admin',
    type: 'frontend',
    label: '管理端',
    port: DEV_ADMIN_PORT,
    url: `http://${DEV_HOST}:${DEV_ADMIN_PORT}/admin/`,
    workspacePath: 'apps/admin'
  }
]

function normalizeUrl(rawValue = '') {
  return String(rawValue || '')
    .trim()
    .replace(/\/+$/, '')
}

export function getFrontendServiceConfig(workspaceArg) {
  const normalized = String(workspaceArg || '').trim().replace(/\\/g, '/')
  return DEV_SERVICES.find((service) => service.workspacePath === normalized) || null
}

export function getDevRuntimeFilePath(serviceKey) {
  return path.join(devRuntimeDir, `${serviceKey}.json`)
}

export function hasPlaywrightBackendEnv(env = process.env) {
  return Boolean(
    normalizeUrl(env.PLAYWRIGHT_BACKEND_BASE_URL) ||
      String(env.PLAYWRIGHT_BACKEND_PORT || '').trim()
  )
}

export function isDefaultApiBaseUrl(rawValue) {
  return normalizeUrl(rawValue) === DEFAULT_API_BASE_URL
}

export function resolveFrontendApiBaseUrl(env = process.env, { forceDefault = false } = {}) {
  if (forceDefault) {
    return DEFAULT_API_BASE_URL
  }

  const explicitApiBaseUrl = normalizeUrl(env.VITE_API_BASE_URL)
  if (explicitApiBaseUrl && hasPlaywrightBackendEnv(env)) {
    return explicitApiBaseUrl
  }

  return DEFAULT_API_BASE_URL
}

export function resolveFrontendAgentBaseUrl(env = process.env, { forceDefault = false } = {}) {
  if (forceDefault) {
    return DEFAULT_AGENT_BASE_URL
  }

  return normalizeUrl(env.VITE_AGENT_BASE_URL) || DEFAULT_AGENT_BASE_URL
}

export function createViteDevEnv(
  env = process.env,
  { forceDefaultApiBase = false, forceDefaultAgentBase = false } = {}
) {
  const nextEnv = { ...env }
  delete nextEnv.PLAYWRIGHT_BACKEND_BASE_URL
  delete nextEnv.PLAYWRIGHT_BACKEND_PORT
  nextEnv.VITE_API_BASE_URL = resolveFrontendApiBaseUrl(env, {
    forceDefault: forceDefaultApiBase
  })
  nextEnv.VITE_AGENT_BASE_URL = resolveFrontendAgentBaseUrl(env, {
    forceDefault: forceDefaultAgentBase
  })
  return nextEnv
}
