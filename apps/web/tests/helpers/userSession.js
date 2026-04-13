import { expect } from '@playwright/test'
import { BACKEND_BASE_URL } from './backendRuntime.js'

export { BACKEND_BASE_URL }

const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}
const SUBJECTIVE_FIXTURE_YEAR = 2026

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

async function getQuestionFixtureByType(request, type) {
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
  const years = Array.isArray(yearsPayload?.years)
    ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0)
    : []

  expect(years.length).toBeGreaterThan(0)
  const candidateYears = type === 'subjective'
    ? years.filter((year) => year === SUBJECTIVE_FIXTURE_YEAR)
    : years

  expect(candidateYears.length).toBeGreaterThan(0)

  for (const year of candidateYears) {
    const listPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions?year=${year}&limit=1000`)
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find((item) => {
      if (type === 'subjective') {
        return item?.type === 'subjective' && (item?.gradingRubric?.subQuestions?.length || 0) > 0
      }
      return item?.type === 'choice' && Array.isArray(item?.options) && item.options.length >= 2
    })

    if (targetQuestion) {
      return {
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

export async function getNonDefaultChoiceFixture(request) {
  const defaultFixture = await getChoiceFixture(request)
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
  const years = Array.isArray(yearsPayload?.years)
    ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0)
    : []

  for (const year of years) {
    if (year === Number(defaultFixture.year || 0)) continue

    const listPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions?year=${year}&limit=1000`)
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find(
      (item) => item?.type === 'choice' && Array.isArray(item?.options) && item.options.length >= 2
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

async function ensurePracticeMatrixReady(page, subject) {
  await expect(page.locator('.special-layout')).toBeVisible()

  const subjectLabel = SUBJECT_LABEL_MAP[subject]
  if (subjectLabel) {
    await page
      .locator('.subject-switcher .subject-chip')
      .filter({ hasText: subjectLabel })
      .first()
      .click()
  }

  const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
  await practiceButton.click()
  await expect(practiceButton).toHaveClass(/active/)
}

export async function openChoiceQuestion(page, year, questionId, subject = 'ds') {
  await page.goto('/')
  await ensurePracticeMatrixReady(page, subject)
  const questionButton = page.locator('.q-cell').filter({ hasText: new RegExp(`^${String(year).slice(-2)}\\s*${questionId}$`) }).first()
  await questionButton.waitFor()
  await questionButton.click()
  await expect(page.locator('.drawer.open')).toBeVisible()
}

export async function openSubjectiveQuestion(page, year, questionId, subject = 'ds') {
  await page.goto('/')
  await ensurePracticeMatrixReady(page, subject)
  const questionButton = page.locator('.q-cell').filter({ hasText: new RegExp(`^${String(year).slice(-2)}\\s*${questionId}$`) }).first()
  await questionButton.waitFor()
  await questionButton.click()
  await expect(page.locator('.drawer.open')).toBeVisible()
}

export async function closeDrawer(page) {
  const closeButton = page.locator('.drawer .close-btn').last()
  await closeButton.click()
  await expect(page.locator('.drawer.open')).toBeHidden()
}

export async function expectProtectedLoginGate(page) {
  await expect(page.getByText('需要登录', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: '登录后继续前往当前页面' })).toBeVisible()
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
  await registerDialog.getByRole('button', { name: '注册并登录' }).click()

  await expect(registerDialog).toBeHidden()
  await expect(page.locator('.user-pill .user-name')).toHaveText(credentials.nickname)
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

export async function writeAuthSessionToPage(page, authPayload, startPath = '/practice') {
  await page.goto(startPath)
  await page.evaluate((session) => {
    sessionStorage.setItem('auth.session.v1', JSON.stringify({
      user: session.user,
      accessToken: session.accessToken,
      refreshToken: session.refreshToken || ''
    }))
  }, authPayload)
}
