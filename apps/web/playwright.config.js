import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, devices } from '@playwright/test'
import { buildBackendPythonCommand, resolveApiDir } from '../../scripts/backend-python.mjs'
import { createPlaywrightE2ERuntime, ensureLocalNoProxy } from '../../scripts/playwright-e2e-runtime.mjs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const apiDir = resolveApiDir(path.resolve(__dirname, '../api'))

ensureLocalNoProxy()
const e2eRuntime = await createPlaywrightE2ERuntime({ label: 'web-playwright' })

export default defineConfig({
  testDir: './tests',
  timeout: 120_000,
  expect: {
    timeout: 10_000
  },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: 'http://127.0.0.1:5173',
    headless: true,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off'
  },
  projects: [
    {
      name: 'desktop-edge',
      testMatch: /.*\.edge\.spec\.js$/,
      use: {
        browserName: 'chromium',
        channel: 'msedge',
        viewport: {
          width: 1440,
          height: 1000
        }
      }
    },
    {
      name: 'mobile-chromium',
      testMatch: /.*\.mobile\.spec\.js$/,
      use: {
        ...devices['Pixel 7']
      }
    }
  ],
  webServer: [
    {
      command: buildBackendPythonCommand(['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(e2eRuntime.backendPort)], apiDir),
      url: e2eRuntime.healthcheckUrl,
      cwd: apiDir,
      reuseExistingServer: false,
      timeout: 120_000,
      env: e2eRuntime.serverEnv
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5173 --strictPort',
      url: 'http://127.0.0.1:5173',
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
