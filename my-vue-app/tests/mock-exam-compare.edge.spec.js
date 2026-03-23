import { expect, test } from '@playwright/test'
import {
  BACKEND_BASE_URL,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  fetchJson,
  getAccessToken,
  registerAccount
} from './helpers/userSession'

async function seedSubmittedExamSessions(request, token, years) {
  for (const year of years) {
    const createPayload = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
      method: 'POST',
      data: JSON.stringify({
        mode: 'year_full',
        year,
        durationMinutes: 180
      }),
      headers: { 'Content-Type': 'application/json' }
    })

    const sessionId = Number(createPayload?.session?.id || 0)
    expect(sessionId).toBeGreaterThan(0)

    const submitPayload = await fetchAuthedJson(request, token, `/api/v1/exams/sessions/${sessionId}/submit`, {
      method: 'POST'
    })
    expect(submitPayload?.status).toBe('submitted')
  }
}

test.describe.serial('模考首页跨年份对照 Edge 测试', () => {
  test('可以切换跨年份对照、展开收起记录，并进入报告和复盘', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_compare', '对照测试员')
    let accessToken = ''

    try {
      const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
      const years = Array.isArray(yearsPayload?.years) ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0) : []
      expect(years.length).toBeGreaterThanOrEqual(6)
      const seededYears = years.slice(0, 6)
      const selectedYear = seededYears[0]

      await page.goto('/')
      await page.getByRole('button', { name: '登录' }).click()
      await registerAccount(page, credentials)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await seedSubmittedExamSessions(request, accessToken, seededYears)

      await page.goto('/')
      await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.locator('.year-nav-item', { hasText: String(selectedYear) }).first().click()
      await page.getByRole('button', { name: '跨年份对照' }).click()
      await expect(page.locator('.record-tab.active')).toContainText('跨年份对照')
      await expect(page.getByText('跨年份对照').last()).toBeVisible()

      const compactRows = page.locator('.compact-task-item')
      await expect(compactRows).toHaveCount(4)
      await expect(compactRows.first().locator('.status-tag')).toBeVisible()
      await expect(compactRows.first().getByRole('button', { name: '查看报告' })).toBeVisible()
      await expect(compactRows.first().getByRole('button', { name: '进入复盘' })).toBeVisible()

      await page.getByRole('button', { name: '查看更多' }).click()
      await expect(page.getByRole('button', { name: '收起记录' })).toBeVisible()
      await expect(compactRows).toHaveCount(5)

      await page.getByRole('button', { name: '收起记录' }).click()
      await expect(page.getByRole('button', { name: '查看更多' })).toBeVisible()
      await expect(compactRows).toHaveCount(4)

      await compactRows.first().getByRole('button', { name: '查看报告' }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()
      await page.getByRole('button', { name: '返回模拟考试首页', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.getByRole('button', { name: '跨年份对照' }).click()
      await page.locator('.compact-task-item').first().getByRole('button', { name: '进入复盘' }).click()
      await expect(page.locator('.exam-review-view')).toBeVisible()
      await page.getByRole('button', { name: '返回整卷模拟首页' }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
