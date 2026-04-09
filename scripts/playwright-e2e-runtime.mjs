import net from 'node:net'
import process from 'node:process'

const DEFAULT_LOCAL_HOST = '127.0.0.1'
const DEFAULT_BACKEND_BASE_URL = `http://${DEFAULT_LOCAL_HOST}:8000`
const LOCAL_NO_PROXY_HOSTS = [DEFAULT_LOCAL_HOST, 'localhost']

export function ensureLocalNoProxy() {
  const current = String(process.env.NO_PROXY || process.env.no_proxy || '')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)

  const merged = Array.from(new Set([...current, ...LOCAL_NO_PROXY_HOSTS]))
  process.env.NO_PROXY = merged.join(',')
  process.env.no_proxy = process.env.NO_PROXY
}

export function getPlaywrightBackendBaseUrl() {
  return String(process.env.PLAYWRIGHT_BACKEND_BASE_URL || DEFAULT_BACKEND_BASE_URL)
    .trim()
    .replace(/\/+$/, '')
}

export async function findAvailablePort(host = DEFAULT_LOCAL_HOST) {
  return await new Promise((resolve, reject) => {
    const server = net.createServer()
    server.unref()
    server.on('error', (error) => {
      reject(new Error(`Failed to allocate an E2E backend port on ${host}: ${error.message}`))
    })

    server.listen(0, host, () => {
      const address = server.address()
      if (!address || typeof address === 'string') {
        server.close(() => {
          reject(new Error(`Failed to resolve an E2E backend port on ${host}.`))
        })
        return
      }

      server.close((error) => {
        if (error) {
          reject(new Error(`Allocated E2E backend port ${address.port} on ${host} but failed to release it: ${error.message}`))
          return
        }

        resolve(address.port)
      })
    })
  })
}

export async function createPlaywrightE2ERuntime({ host = DEFAULT_LOCAL_HOST, label = 'playwright-e2e' } = {}) {
  const existingBaseUrl = getPlaywrightBackendBaseUrl()
  const isUsingProvidedBaseUrl = existingBaseUrl !== DEFAULT_BACKEND_BASE_URL || Boolean(process.env.PLAYWRIGHT_BACKEND_BASE_URL)
  const backendBaseUrl = isUsingProvidedBaseUrl ? existingBaseUrl : `http://${host}:${await findAvailablePort(host)}`
  const parsedUrl = new URL(backendBaseUrl)
  const backendPort = Number(parsedUrl.port || (parsedUrl.protocol === 'https:' ? 443 : 80))
  const healthcheckUrl = `${backendBaseUrl}/api/v1/health`

  process.env.PLAYWRIGHT_BACKEND_PORT = String(backendPort)
  process.env.PLAYWRIGHT_BACKEND_BASE_URL = backendBaseUrl

  const serverEnv = {
    ...process.env,
    PLAYWRIGHT_BACKEND_PORT: String(backendPort),
    PLAYWRIGHT_BACKEND_BASE_URL: backendBaseUrl
  }

  console.log(`[${label}] backendBaseUrl=${backendBaseUrl}`)

  return {
    backendPort,
    backendBaseUrl,
    healthcheckUrl,
    serverEnv
  }
}
