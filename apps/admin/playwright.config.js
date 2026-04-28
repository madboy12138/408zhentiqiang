import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from '@playwright/test'
import { resolveDesktopBrowserUse } from '../../scripts/playwright-browser.mjs'
import { buildBackendPythonCommand, resolveApiDir } from '../../scripts/backend-python.mjs'
import {
  createPlaywrightE2ERuntime,
  ensureLocalNoProxy,
  resolvePlaywrightFrontendBaseUrl
} from '../../scripts/playwright-e2e-runtime.mjs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const apiDir = resolveApiDir(path.resolve(__dirname, '../api'))
const host = '127.0.0.1'

ensureLocalNoProxy()
const e2eRuntime = await createPlaywrightE2ERuntime({ label: 'admin-playwright' })
const learningBaseUrl = await resolvePlaywrightFrontendBaseUrl({
  envName: 'PLAYWRIGHT_ADMIN_LEARNING_BASE_URL',
  host,
  usedBaseUrls: [e2eRuntime.backendBaseUrl]
})
const adminBaseUrl = await resolvePlaywrightFrontendBaseUrl({
  envName: 'PLAYWRIGHT_ADMIN_BASE_URL',
  host,
  usedBaseUrls: [e2eRuntime.backendBaseUrl, learningBaseUrl]
})
const aiMockBaseUrl = await resolvePlaywrightFrontendBaseUrl({
  envName: 'PLAYWRIGHT_ADMIN_AI_MOCK_BASE_URL',
  host,
  usedBaseUrls: [e2eRuntime.backendBaseUrl, learningBaseUrl, adminBaseUrl]
})
process.env.ADMIN_E2E_LEARNING_BASE_URL = learningBaseUrl
const learningPort = new URL(learningBaseUrl).port
const adminPort = new URL(adminBaseUrl).port
const aiMockPort = new URL(aiMockBaseUrl).port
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
const desktopBrowserUse = resolveDesktopBrowserUse({ label: 'admin-playwright' })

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
    baseURL: adminBaseUrl,
    ...desktopBrowserUse,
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
      command: `node ../../scripts/e2e-ai-mock.mjs --host ${host} --port ${aiMockPort}`,
      url: `${aiMockBaseUrl}/health`,
      cwd: __dirname,
      reuseExistingServer: false,
      timeout: 120_000
    },
    {
      command: buildBackendPythonCommand(['scripts/start_admin_e2e_backend.py', '--host', '127.0.0.1', '--port', String(e2eRuntime.backendPort)], apiDir),
      url: e2eRuntime.healthcheckUrl,
      cwd: apiDir,
      // Always start the isolated E2E backend instead of accidentally reusing a real dev server.
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...e2eRuntime.serverEnv,
        ...aiMockEnv,
        CORS_ORIGINS: `${learningBaseUrl},${adminBaseUrl}`
      }
    },
    {
      command: `npm run dev -- --host ${host} --port ${learningPort} --strictPort`,
      url: learningBaseUrl,
      cwd: path.resolve(__dirname, '../web'),
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...e2eRuntime.serverEnv,
        VITE_API_BASE_URL: e2eRuntime.backendBaseUrl
      }
    },
    {
      command: `npm run dev -- --host ${host} --port ${adminPort} --strictPort`,
      url: `${adminBaseUrl}/admin/login`,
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
