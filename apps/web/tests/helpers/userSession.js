import { expect } from '@playwright/test'
import { BACKEND_BASE_URL } from './backendRuntime.js'

export { BACKEND_BASE_URL }
export const E2E_EXAM_CODE = '408'

const SUBJECTIVE_FIXTURE_YEAR = 2026

function normalizeQuestionType(item) {
  return String(item?.questionType || '').trim()
}

function normalizeAcceptedAliases(item) {
  const aliases = item?.gradingRubric?.extension?.acceptedAliases
  return Array.isArray(aliases)
    ? aliases.map((alias) => String(alias || '').trim()).filter(Boolean)
    : []
}

function escapeRegExp(value) {
  return String(value || '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function appendQueryToPath(pathOrUrl, query = {}) {
  const isAbsolute = /^[a-z]+:\/\//i.test(String(pathOrUrl || ''))
  const url = isAbsolute ? new URL(pathOrUrl) : new URL(pathOrUrl, 'http://codex.local')

  Object.entries(query || {}).forEach(([key, value]) => {
    const normalizedKey = String(key || '').trim()
    if (!normalizedKey) return

    if (value == null || String(value).trim() === '') {
      url.searchParams.delete(normalizedKey)
      return
    }

    url.searchParams.set(normalizedKey, String(value))
  })

  if (isAbsolute) {
    return url.toString()
  }

  return `${url.pathname}${url.search}${url.hash}`
}

export function buildExamPath(path = '/agent', examCode = E2E_EXAM_CODE, extraQuery = {}) {
  return appendQueryToPath(path, {
    exam: examCode,
    ...extraQuery
  })
}

export function buildExamApiPath(path, extraQuery = {}, examCode = E2E_EXAM_CODE) {
  return appendQueryToPath(path, {
    examCode,
    ...extraQuery
  })
}

export function buildBackendUrl(path, query = {}) {
  return `${BACKEND_BASE_URL}${appendQueryToPath(path, query)}`
}

export function createCredentials(prefix = 'edge_user', nicknamePrefix = '测试员') {
  const seed = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  return {
    account: `${prefix}_${seed}`,
    password: `Pw${seed}!`,
    nickname: `${nicknamePrefix}${seed}`
  }
}

export async function fetchJson(request, url, options = {}) {
  const response = await request.fetch(url, options)
  expect(response.ok()).toBeTruthy()
  return await response.json()
}

export async function registerAccountByApi(request, credentials) {
  return await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/auth/register`, {
    method: 'POST',
    data: JSON.stringify({
      account: credentials.account,
      password: credentials.password,
      name: credentials.nickname
    }),
    headers: {
      'Content-Type': 'application/json'
    }
  })
}

export async function fetchAuthedJson(request, token, path, options = {}) {
  return await fetchJson(request, `${BACKEND_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${token}`
    }
  })
}

async function getQuestionFixtureByType(request, type, options = {}) {
  const examCode = String(options.examCode || E2E_EXAM_CODE)
  const yearsPayload = await fetchJson(request, buildBackendUrl('/api/v1/questions/years', { examCode }))
  const years = Array.isArray(yearsPayload?.years)
    ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0)
    : []

  expect(years.length).toBeGreaterThan(0)
  const candidateYears = type === 'subjective'
    ? years.filter((year) => year === SUBJECTIVE_FIXTURE_YEAR)
    : years

  expect(candidateYears.length).toBeGreaterThan(0)

  for (const year of candidateYears) {
    const listPayload = await fetchJson(
      request,
      buildBackendUrl('/api/v1/questions', { examCode, year, limit: 1000 })
    )
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find((item) => {
      if (type === 'subjective') {
        return normalizeQuestionType(item) !== 'choice' && (item?.gradingRubric?.subQuestions?.length || 0) > 0
      }
      return normalizeQuestionType(item) === 'choice' && Array.isArray(item?.options) && item.options.length >= 2
    })

    if (targetQuestion) {
      return {
        examCode,
        year,
        question: targetQuestion
      }
    }
  }

  if (type === 'subjective') {
    throw new Error(`未找到 ${SUBJECTIVE_FIXTURE_YEAR} 年已配置评分依据的主观题测试数据`)
  }

  throw new Error(`未找到可用的 ${type} 题测试数据`)
}

export async function getChoiceFixture(request) {
  return await getQuestionFixtureByType(request, 'choice')
}

export async function getBlankFixture(request) {
  const examCode = '301'
  const preferredYear = 2019
  const preferredQuestionId = 9

  const preferredYearPayload = await fetchJson(
    request,
    buildBackendUrl('/api/v1/questions', { examCode, year: preferredYear, limit: 1000 })
  )
  const preferredItems = Array.isArray(preferredYearPayload?.items) ? preferredYearPayload.items : []
  const preferredQuestion = preferredItems.find(
    (item) =>
      normalizeQuestionType(item) === 'blank' &&
      Number(item?.questionId || 0) === preferredQuestionId
  )

  if (preferredQuestion) {
    return {
      examCode,
      year: preferredYear,
      question: preferredQuestion
    }
  }

  const preferredFallbackQuestion = preferredItems.find((item) => {
    return normalizeQuestionType(item) === 'blank' && normalizeAcceptedAliases(item).length > 0
  })

  if (preferredFallbackQuestion) {
    return {
      examCode,
      year: preferredYear,
      question: preferredFallbackQuestion
    }
  }

  const yearsPayload = await fetchJson(request, buildBackendUrl('/api/v1/questions/years', { examCode }))
  const years = Array.isArray(yearsPayload?.years)
    ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0)
    : []

  for (const year of years) {
    const listPayload = await fetchJson(
      request,
      buildBackendUrl('/api/v1/questions', { examCode, year, limit: 1000 })
    )
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find((item) => {
      return normalizeQuestionType(item) === 'blank' && normalizeAcceptedAliases(item).length > 0
    })

    if (targetQuestion) {
      return {
        examCode,
        year,
        question: targetQuestion
      }
    }
  }

  throw new Error(`未找到 ${examCode} 下可用的填空题测试数据`)
}

export async function getNonDefaultChoiceFixture(request) {
  const defaultFixture = await getChoiceFixture(request)
  const yearsPayload = await fetchJson(request, buildBackendUrl('/api/v1/questions/years', { examCode: E2E_EXAM_CODE }))
  const years = Array.isArray(yearsPayload?.years)
    ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0)
    : []

  for (const year of years) {
    if (year === Number(defaultFixture.year || 0)) continue

    const listPayload = await fetchJson(
      request,
      buildBackendUrl('/api/v1/questions', { examCode: E2E_EXAM_CODE, year, limit: 1000 })
    )
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find(
      (item) => normalizeQuestionType(item) === 'choice' && Array.isArray(item?.options) && item.options.length >= 2
    )

    if (targetQuestion) {
      return {
        year,
        question: targetQuestion
      }
    }
  }

  return defaultFixture
}

export async function getSubjectiveFixture(request) {
  return await getQuestionFixtureByType(request, 'subjective')
}

export async function closeDrawer(page) {
  const closeButton = page.locator('.drawer .close-btn').last()
  await closeButton.click()
  await expect(page.locator('.drawer.open')).toBeHidden()
}

export async function expectProtectedLoginGate(page) {
  await expect(page.getByText('需要登录', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: '登录后继续' })).toBeVisible()
  const gateButton = page.getByRole('button', { name: '登录后继续' })
  await expect(gateButton).toBeVisible()
  return gateButton
}

export async function openLoginDialogFromProtectedGate(page) {
  const gateButton = await expectProtectedLoginGate(page)
  await gateButton.click()
  const loginDialog = page.getByRole('dialog', { name: '登录' })
  await expect(loginDialog).toBeVisible()
  return loginDialog
}

export async function registerAccount(page, credentials) {
  const loginDialog = page.getByRole('dialog', { name: '登录' })
  await expect(loginDialog).toBeVisible()
  await loginDialog.getByText('立即注册').click()

  const registerDialog = page.getByRole('dialog', { name: '注册' })
  await expect(registerDialog).toBeVisible()
  const inputs = registerDialog.locator('input')
  await inputs.nth(0).fill(credentials.nickname)
  await inputs.nth(1).fill(credentials.account)
  await inputs.nth(2).fill(credentials.password)
  await inputs.nth(3).fill(credentials.password)
  await registerDialog.getByRole('button', { name: /^(创建并继续|注册并登录)$/ }).click()

  await expect(registerDialog).toBeHidden()
  await expect(page.locator('.account-dock .trigger-text .primary')).toContainText(credentials.nickname)
}

export async function getAccessToken(page) {
  return await page.evaluate(() => {
    const raw = sessionStorage.getItem('auth.session.v1')
    if (!raw) return ''
    const parsed = JSON.parse(raw)
    return parsed?.accessToken || ''
  })
}

export async function deleteAccountByApi(request, token, password) {
  const response = await request.fetch(`${BACKEND_BASE_URL}/api/v1/auth/account/delete`, {
    method: 'POST',
    data: JSON.stringify({ password }),
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json'
    }
  })

  return response.ok()
}

export async function writeAuthSessionToPage(page, authPayload, startPath = '/agent') {
  await page.goto(buildExamPath(startPath))
  await page.evaluate((session) => {
    sessionStorage.setItem('auth.session.v1', JSON.stringify({
      user: session.user,
      accessToken: session.accessToken,
      refreshToken: session.refreshToken || ''
    }))
  }, authPayload)
}

export function getExamChoiceOptionButton(page, optionKey) {
  const normalizedKey = String(optionKey || '').trim().toUpperCase()
  return page
    .locator('.exam-question-panel .options-grid')
    .getByRole('button', { name: new RegExp(`^${escapeRegExp(normalizedKey)}`) })
    .first()
}

export function getExamBottomActionBar(page) {
  return page.locator('.exam-question-panel .bottom-action-bar')
}

export function getExamBottomActionButtons(page) {
  return page.locator('.exam-question-panel .bottom-action-bar button')
}
