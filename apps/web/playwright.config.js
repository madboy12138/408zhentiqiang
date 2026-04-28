import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, devices } from '@playwright/test'
import { resolveDesktopBrowserUse } from '../../scripts/playwright-browser.mjs'
import {
  buildAgentPythonCommand,
  buildBackendPythonCommand,
  resolveAgentDir,
  resolveApiDir
} from '../../scripts/backend-python.mjs'
import {
  createPlaywrightE2ERuntime,
  ensureLocalNoProxy,
  resolvePlaywrightFrontendBaseUrl
} from '../../scripts/playwright-e2e-runtime.mjs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const apiDir = resolveApiDir(path.resolve(__dirname, '../api'))
const agentDir = resolveAgentDir(path.resolve(__dirname, '../agent'))
const host = '127.0.0.1'

ensureLocalNoProxy()
const e2eRuntime = await createPlaywrightE2ERuntime({ label: 'web-playwright' })
const webBaseUrl = await resolvePlaywrightFrontendBaseUrl({
  envName: 'PLAYWRIGHT_WEB_BASE_URL',
  host,
  usedBaseUrls: [e2eRuntime.backendBaseUrl]
})
const aiMockBaseUrl = await resolvePlaywrightFrontendBaseUrl({
  envName: 'PLAYWRIGHT_WEB_AI_MOCK_BASE_URL',
  host,
  usedBaseUrls: [e2eRuntime.backendBaseUrl, webBaseUrl]
})
const agentBaseUrl = await resolvePlaywrightFrontendBaseUrl({
  envName: 'PLAYWRIGHT_AGENT_BASE_URL',
  host,
  usedBaseUrls: [webBaseUrl, aiMockBaseUrl, e2eRuntime.backendBaseUrl]
})
const webPort = new URL(webBaseUrl).port
const aiMockPort = new URL(aiMockBaseUrl).port
const agentPort = new URL(agentBaseUrl).port
const aiMockEnv = {
  LLM_API_SUBJECTIVE_OCR_API_KEY: 'e2e-dummy-key',
  LLM_API_SUBJECTIVE_OCR_BASE_URL: aiMockBaseUrl,
  LLM_API_SUBJECTIVE_OCR_MODEL: 'e2e-ai-mock',
  LLM_API_SUBJECTIVE_OCR_TRUST_ENV: 'false',
  LLM_API_SUBJECTIVE_GRADING_API_KEY: 'e2e-dummy-key',
  LLM_API_SUBJECTIVE_GRADING_BASE_URL: aiMockBaseUrl,
  LLM_API_SUBJECTIVE_GRADING_MODEL: 'e2e-ai-mock',
  LLM_API_SUBJECTIVE_GRADING_TRUST_ENV: 'false',
  LLM_API_RUBRIC_GENERATION_API_KEY: 'e2e-dummy-key',
  LLM_API_RUBRIC_GENERATION_BASE_URL: aiMockBaseUrl,
  LLM_API_RUBRIC_GENERATION_MODEL: 'e2e-ai-mock',
  LLM_API_RUBRIC_GENERATION_TRUST_ENV: 'false'
}
const desktopBrowserUse = resolveDesktopBrowserUse({ label: 'web-playwright' })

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
    baseURL: webBaseUrl,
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
        ...desktopBrowserUse,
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
      command: `node ../../scripts/e2e-ai-mock.mjs --host ${host} --port ${aiMockPort}`,
      url: `${aiMockBaseUrl}/health`,
      cwd: __dirname,
      reuseExistingServer: false,
      timeout: 120_000
    },
    {
      command: buildBackendPythonCommand(['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(e2eRuntime.backendPort)], apiDir),
      url: e2eRuntime.healthcheckUrl,
      cwd: apiDir,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...e2eRuntime.serverEnv,
        ...aiMockEnv,
        CORS_ORIGINS: webBaseUrl
      }
    },
    {
      command: buildAgentPythonCommand(['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(agentPort)], agentDir),
      url: `${agentBaseUrl}/api/v1/healthz`,
      cwd: agentDir,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...e2eRuntime.serverEnv,
        CORS_ORIGINS: JSON.stringify([webBaseUrl])
      }
    },
    {
      command: `npm run dev -- --host ${host} --port ${webPort} --strictPort`,
      url: webBaseUrl,
      cwd: __dirname,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...e2eRuntime.serverEnv,
        VITE_API_BASE_URL: e2eRuntime.backendBaseUrl,
        VITE_AGENT_BASE_URL: agentBaseUrl
      }
    }
  ]
})
