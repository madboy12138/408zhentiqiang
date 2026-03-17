import { expect } from '@playwright/test'

export const BACKEND_BASE_URL = 'http://127.0.0.1:8000'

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

  for (const year of years) {
    const listPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions?year=${year}&limit=1000`)
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find((item) => {
      if (type === 'subjective') {
        return item?.type === 'subjective'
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

  throw new Error(`未找到可用的 ${type} 题测试数据`)
}

export async function getChoiceFixture(request) {
  return await getQuestionFixtureByType(request, 'choice')
}

export async function getSubjectiveFixture(request) {
  return await getQuestionFixtureByType(request, 'subjective')
}

export async function ensureYearSelected(page, year) {
  const yearTab = page.getByRole('tab', { name: String(year) })
  if (await yearTab.count()) {
    await yearTab.click()
  }
}

export async function openChoiceQuestion(page, year, questionId) {
  await page.goto('/')
  await page.locator('.objective-grid .q-main').first().waitFor()
  await ensureYearSelected(page, year)
  const questionButton = page.locator('.objective-grid .q-main').filter({ hasText: new RegExp(`^${questionId}$`) }).first()
  await questionButton.waitFor()
  await questionButton.click()
  await expect(page.locator('.drawer.open')).toBeVisible()
}

export async function openSubjectiveQuestion(page, year, questionId) {
  await page.goto('/')
  await ensureYearSelected(page, year)
  const questionRow = page.locator('.essay-item', { hasText: `第 ${questionId} 题` }).first()
  await questionRow.waitFor()
  await questionRow.click()
  await expect(page.locator('.drawer.open')).toBeVisible()
}

export async function closeDrawer(page) {
  const closeButton = page.locator('.drawer .close-btn').last()
  await closeButton.click()
  await expect(page.locator('.drawer.open')).toBeHidden()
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
