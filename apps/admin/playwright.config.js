import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from '@playwright/test'
import { buildBackendPythonCommand, resolveApiDir } from '../../scripts/backend-python.mjs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const apiDir = resolveApiDir(path.resolve(__dirname, '../api'))
const localNoProxyHosts = ['127.0.0.1', 'localhost']

function ensureLocalNoProxy() {
  const current = String(process.env.NO_PROXY || process.env.no_proxy || '')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)

  const merged = Array.from(new Set([...current, ...localNoProxyHosts]))
  process.env.NO_PROXY = merged.join(',')
  process.env.no_proxy = process.env.NO_PROXY
}

ensureLocalNoProxy()

export default defineConfig({
  testDir: './tests',
  testMatch: /.*\.edge\.spec\.js$/,
  timeout: 120_000,
  expect: {
    timeout: 10_000
  },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: 'http://127.0.0.1:5174',
    browserName: 'chromium',
    channel: 'msedge',
    headless: true,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',
    viewport: {
      width: 1440,
      height: 1000
    }
  },
  webServer: [
    {
      command: buildBackendPythonCommand(['scripts/start_admin_e2e_backend.py', '--host', '127.0.0.1', '--port', '8000'], apiDir),
      url: 'http://127.0.0.1:8000/api/v1/health',
      cwd: apiDir,
      // Always start the isolated E2E backend instead of accidentally reusing a real dev server.
      reuseExistingServer: false,
      timeout: 120_000
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5173 --strictPort',
      url: 'http://127.0.0.1:5173',
      cwd: path.resolve(__dirname, '../web'),
      reuseExistingServer: true,
      timeout: 120_000
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5174 --strictPort',
      url: 'http://127.0.0.1:5174/admin/login',
      cwd: __dirname,
      reuseExistingServer: true,
      timeout: 120_000
    }
  ]
})
