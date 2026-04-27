/**
 * v2 cutover smoke scope notes:
 * - 场景 3（defer 分支线程解锁）：unit 已覆盖于 apps/agent/tests/test_inline_slice6.py
 *   的 test_agent_runtime_v2_defer_branch_finalizes_placeholder 回归测试。
 * - 场景 4（graph 抛错时线程解锁）：unit 已覆盖于 apps/agent/tests/test_inline_slice6.py
 *   的 test_agent_runtime_v2_graph_error_finalizes_placeholder 回归测试。
 * - 这两类不放进 e2e：需要 mock graph runtime 层或新增后端控制面 endpoint，侵入性过高。
 */
import { execFileSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { expect, test } from '@playwright/test'
import {
  createCredentials,
  deleteAccountByApi,
  registerAccountByApi
} from './helpers/userSession.js'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const repoRoot = path.resolve(__dirname, '../../..')
const DEFAULT_AGENT_BASE_URL = 'http://127.0.0.1:8100'
const AGENT_BASE_URL = normalizeBaseUrl(
  process.env.PLAYWRIGHT_AGENT_BASE_URL ||
  process.env.VITE_AGENT_BASE_URL ||
  DEFAULT_AGENT_BASE_URL
)
const REAL_AGENT_E2E_ENABLED = process.env.RUN_REAL_AGENT_E2E === '1'

const onboardingQuestionPattern = /四门|各科|基础|程度|数据结构|计算机组成|操作系统|计算机网络|工作日|周末|学习节奏|哪年考/
const v2FallbackPattern = /让我再确认一下要怎么帮你/

test.describe.configure({ mode: 'serial' })
test.skip(!REAL_AGENT_E2E_ENABLED, '需要 RUN_REAL_AGENT_E2E=1、真实 Agent 服务与 PostgreSQL 数据库')

function normalizeBaseUrl(value) {
  return String(value || '').trim().replace(/\/+$/, '')
}

function readDotenvValue(filePath, key) {
  if (!fs.existsSync(filePath)) return ''
  const prefix = `${key}=`
  for (const rawLine of fs.readFileSync(filePath, 'utf8').split(/\r?\n/)) {
    const line = rawLine.trim()
    if (!line || line.startsWith('#') || !line.startsWith(prefix)) continue
    let value = line.slice(prefix.length).trim()
    if (value.length >= 2 && value[0] === value[value.length - 1] && ['"', "'"].includes(value[0])) {
      value = value.slice(1, -1)
    }
    return value
  }
  return ''
}

function resolveAgentDatabaseUrl() {
  const raw =
    readDotenvValue(path.join(repoRoot, 'apps/agent/.env'), 'DATABASE_URL') ||
    readDotenvValue(path.join(repoRoot, 'apps/api/.env'), 'DATABASE_URL') ||
    process.env.DATABASE_URL ||
    'postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhentiqiang'

  const normalized = raw.replace(/^postgresql\+[^:]+:\/\//, 'postgresql://')
  if (!normalized.startsWith('postgresql://') && !normalized.startsWith('postgres://')) {
    throw new Error(`v2 smoke 需要 PostgreSQL DATABASE_URL，当前解析到 ${normalized.split(':')[0] || '<empty>'}`)
  }
  return normalized
}

function runPsql(sql) {
  return execFileSync('psql', [
    resolveAgentDatabaseUrl(),
    '-X',
    '-q',
    '-v',
    'ON_ERROR_STOP=1',
    '-t',
    '-A',
    '-c',
    sql
  ], {
    cwd: repoRoot,
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe']
  }).trim()
}

function sqlString(value) {
  return `'${String(value ?? '').replace(/'/g, "''")}'`
}

function parseJsonRow(raw) {
  const text = String(raw || '').trim()
  return text ? JSON.parse(text) : null
}

function readUserProfile(userId) {
  const id = Number(userId)
  if (!Number.isInteger(id) || id <= 0) return null
  return parseJsonRow(runPsql(`
    SELECT json_build_object(
      'daily_minutes_weekday', daily_minutes_weekday,
      'daily_minutes_weekend', daily_minutes_weekend,
      'learning_mode', learning_mode,
      'primary_subject', primary_subject,
      'exam_year', exam_year,
      'onboarding_status', onboarding_status
    )
    FROM kaoyan_agent.user_profile
    WHERE user_id = ${id}
    LIMIT 1;
  `))
}

function seedCompletedOnboarding(userId) {
  const id = Number(userId)
  if (!Number.isInteger(id) || id <= 0) {
    throw new Error(`invalid userId for completed onboarding seed: ${userId}`)
  }

  const assessmentValues = [
    ['DS', 'basic', 'v2 smoke: 数据结构基础'],
    ['CO', 'basic', 'v2 smoke: 计组基础'],
    ['OS', 'basic', 'v2 smoke: 操作系统基础'],
    ['CN', 'basic', 'v2 smoke: 计网基础']
  ].map(([section, level, notes]) => (
    `(${sqlString(randomUUID())}, ${id}, '408', ${sqlString(section)}, ${sqlString(level)}, ${sqlString(notes)})`
  )).join(',\n')

  runPsql(`
    INSERT INTO kaoyan_agent.self_assessments
      (id, user_id, exam_code, section, self_level, notes)
    VALUES
      ${assessmentValues}
    ON CONFLICT (user_id, exam_code, section) DO UPDATE SET
      self_level = EXCLUDED.self_level,
      notes = EXCLUDED.notes;

    INSERT INTO kaoyan_agent.user_profile
      (
        user_id,
        onboarding_status,
        daily_minutes_weekday,
        daily_minutes_weekend,
        learning_mode,
        primary_subject,
        exam_year,
        onboarding_completed_at,
        plan_autopilot_adopted_at,
        onboarding_meta,
        self_assessment_history
      )
    VALUES
      (${id}, 'completed', 120, 180, 'sequential', 'DS', 2027, now(), now(), '{}'::jsonb, '[]'::jsonb)
    ON CONFLICT (user_id) DO UPDATE SET
      onboarding_status = EXCLUDED.onboarding_status,
      daily_minutes_weekday = EXCLUDED.daily_minutes_weekday,
      daily_minutes_weekend = EXCLUDED.daily_minutes_weekend,
      learning_mode = EXCLUDED.learning_mode,
      primary_subject = EXCLUDED.primary_subject,
      exam_year = EXCLUDED.exam_year,
      onboarding_completed_at = COALESCE(kaoyan_agent.user_profile.onboarding_completed_at, now()),
      plan_autopilot_adopted_at = EXCLUDED.plan_autopilot_adopted_at,
      onboarding_meta = EXCLUDED.onboarding_meta,
      self_assessment_history = EXCLUDED.self_assessment_history,
      updated_at = now();

    DELETE FROM kaoyan_agent.study_plans
    WHERE user_id = ${id};

    INSERT INTO kaoyan_agent.study_plans
      (id, user_id, valid_from, valid_to, is_active, manual_override, generation_context_json)
    VALUES
      (${sqlString(randomUUID())}, ${id}, CURRENT_DATE, CURRENT_DATE + 7, TRUE, FALSE, '{}'::jsonb);
  `)
}

async function fetchAgentJson(request, token, pathName, options = {}) {
  const response = await request.fetch(`${AGENT_BASE_URL}${pathName}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${token}`
    }
  })
  const text = await response.text()
  let payload = null
  try {
    payload = text ? JSON.parse(text) : null
  } catch {
    payload = text
  }
  if (!response.ok()) {
    throw new Error(`Agent ${pathName} failed: ${response.status()} ${JSON.stringify(payload)}`)
  }
  return payload
}

async function createRegisteredAgentSession(request, prefix) {
  const credentials = createCredentials(prefix, 'v2Smoke')
  const authPayload = await registerAccountByApi(request, credentials)
  expect(authPayload?.accessToken).toBeTruthy()
  expect(authPayload?.user?.id).toBeTruthy()
  await fetchAgentJson(request, authPayload.accessToken, '/api/v1/me')
  return { authPayload, credentials }
}

async function installAuthSession(page, authPayload) {
  await page.addInitScript((session) => {
    window.sessionStorage.setItem('auth.session.v1', JSON.stringify({
      user: session.user,
      accessToken: session.accessToken,
      refreshToken: session.refreshToken || ''
    }))
  }, authPayload)
}

async function gotoAgentHome(page, authPayload) {
  await installAuthSession(page, authPayload)
  await page.goto('/agent?exam=408')
  await expect(page.locator('.agent-chat-shell')).toBeVisible()
  await expect(page.getByLabel('向 Agent 提问')).toBeEnabled({ timeout: 30_000 })
}

async function sendHomeMessage(page, text) {
  await page.getByLabel('向 Agent 提问').fill(text)
  await page.getByLabel('发送').click()
}

async function latestAssistantText(page) {
  const rows = page.locator('.message-row[data-role="assistant"]')
  const count = await rows.count()
  if (count <= 0) return ''
  const raw = await rows.nth(count - 1).innerText()
  return raw
    .replace(/^Agent\s*/i, '')
    .replace(/回复中\.\.\.|正在停止\.\.\.|已停止/g, '')
    .trim()
}

async function installStreamingProbe(page) {
  await page.evaluate(() => {
    const probe = {
      sawAssistantPlaceholder: false,
      sawReplyingText: false,
      sawStopButton: false
    }

    function check() {
      const assistantStreaming = document.querySelector('.message-row[data-role="assistant"] .typing-dot')
      const stopButton = document.querySelector('.home-composer .send-btn.stop-state')
      if (assistantStreaming) {
        probe.sawAssistantPlaceholder = true
        if ((assistantStreaming.textContent || '').includes('回复中')) {
          probe.sawReplyingText = true
        }
      }
      if (stopButton) {
        probe.sawStopButton = true
      }
      window.__v2CutoverSmokeProbe = probe
    }

    const observer = new MutationObserver(check)
    observer.observe(document.body, {
      attributes: true,
      childList: true,
      characterData: true,
      subtree: true
    })
    window.__v2CutoverSmokeObserver = observer
    window.__v2CutoverSmokeProbe = probe
    check()
  })
}

test('onboarding 阶段字段持久化且路由进入 onboarding 子流程', async ({ page, request }) => {
  const { authPayload, credentials } = await createRegisteredAgentSession(request, 'v2_onboarding')
  try {
    await gotoAgentHome(page, authPayload)

    const assistantRows = page.locator('.message-row[data-role="assistant"]')
    const assistantCountBefore = await assistantRows.count()
    await sendHomeMessage(page, '我考 408，每天 2 小时')

    await expect.poll(async () => await assistantRows.count(), {
      timeout: 60_000,
      intervals: [500, 1000, 2000]
    }).toBeGreaterThan(assistantCountBefore)

    await expect.poll(async () => await latestAssistantText(page), {
      timeout: 60_000,
      intervals: [500, 1000, 2000]
    }).toMatch(onboardingQuestionPattern)

    const replyText = await latestAssistantText(page)
    expect(replyText).toMatch(onboardingQuestionPattern)
    expect(replyText).not.toMatch(v2FallbackPattern)

    await expect.poll(() => readUserProfile(authPayload.user.id)?.daily_minutes_weekday ?? null, {
      timeout: 60_000,
      intervals: [500, 1000, 2000]
    }).toBe(120)
  } finally {
    await deleteAccountByApi(request, authPayload.accessToken, credentials.password).catch(() => false)
  }
})

test('v2 路径起手有 assistant placeholder，完成后回到 idle 且回复不空', async ({ page, request }) => {
  const { authPayload, credentials } = await createRegisteredAgentSession(request, 'v2_completed')
  try {
    seedCompletedOnboarding(authPayload.user.id)
    await gotoAgentHome(page, authPayload)
    await installStreamingProbe(page)

    const assistantRows = page.locator('.message-row[data-role="assistant"]')
    const assistantCountBefore = await assistantRows.count()
    await sendHomeMessage(page, '今天怎么安排')

    await expect.poll(async () => {
      return await page.evaluate(() => Boolean(window.__v2CutoverSmokeProbe?.sawAssistantPlaceholder))
    }, {
      timeout: 10_000,
      intervals: [100, 250, 500]
    }).toBe(true)
    await expect.poll(async () => {
      return await page.evaluate(() => Boolean(window.__v2CutoverSmokeProbe?.sawReplyingText))
    }, {
      timeout: 10_000,
      intervals: [100, 250, 500]
    }).toBe(true)
    await expect.poll(async () => {
      return await page.evaluate(() => Boolean(window.__v2CutoverSmokeProbe?.sawStopButton))
    }, {
      timeout: 10_000,
      intervals: [100, 250, 500]
    }).toBe(true)

    await expect(page.locator('.home-composer .send-btn.stop-state')).toHaveCount(0, { timeout: 90_000 })
    await expect.poll(async () => await assistantRows.count(), {
      timeout: 90_000,
      intervals: [500, 1000, 2000]
    }).toBeGreaterThan(assistantCountBefore)
    await expect.poll(async () => (await latestAssistantText(page)).length, {
      timeout: 90_000,
      intervals: [500, 1000, 2000]
    }).toBeGreaterThan(0)

    const replyText = await latestAssistantText(page)
    expect(replyText.length).toBeGreaterThan(0)
  } finally {
    await deleteAccountByApi(request, authPayload.accessToken, credentials.password).catch(() => false)
  }
})
