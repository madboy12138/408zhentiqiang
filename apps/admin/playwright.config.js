import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from '@playwright/test'
import { buildBackendPythonCommand, resolveApiDir } from '../../scripts/backend-python.mjs'
import { createPlaywrightE2ERuntime, ensureLocalNoProxy } from '../../scripts/playwright-e2e-runtime.mjs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const apiDir = resolveApiDir(path.resolve(__dirname, '../api'))

ensureLocalNoProxy()
const e2eRuntime = await createPlaywrightE2ERuntime({ label: 'admin-playwright' })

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
      command: buildBackendPythonCommand(['scripts/start_admin_e2e_backend.py', '--host', '127.0.0.1', '--port', String(e2eRuntime.backendPort)], apiDir),
      url: e2eRuntime.healthcheckUrl,
      cwd: apiDir,
      // Always start the isolated E2E backend instead of accidentally reusing a real dev server.
      reuseExistingServer: false,
      timeout: 120_000,
      env: e2eRuntime.serverEnv
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5173 --strictPort',
      url: 'http://127.0.0.1:5173',
      cwd: path.resolve(__dirname, '../web'),
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...e2eRuntime.serverEnv,
        VITE_API_BASE_URL: e2eRuntime.backendBaseUrl
      }
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5174 --strictPort',
      url: 'http://127.0.0.1:5174/admin/login',
      cwd: __dirname,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...e2eRuntime.serverEnv,
        VITE_API_BASE_URL: e2eRuntime.backendBaseUrl
      }
    }
  ]
})
