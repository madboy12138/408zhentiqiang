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

test.describe.serial('模考首页本年记录 Edge 测试', () => {
  test('底部记录区只展示当前选中年份的模考流水', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_year_records', '年份记录员')
    let accessToken = ''

    try {
      const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
      const years = Array.isArray(yearsPayload?.years) ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0) : []
      expect(years.length).toBeGreaterThanOrEqual(2)
      const seededYears = years.slice(0, 2)
      const firstYear = seededYears[0]
      const secondYear = seededYears[1]

      await page.goto('/')
      await page.getByRole('button', { name: '登录' }).click()
      await registerAccount(page, credentials)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await seedSubmittedExamSessions(request, accessToken, [firstYear, firstYear, secondYear])

      await page.goto('/')
      await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await expect(page.getByText('历次模考记录').first()).toBeVisible()
      await expect(page.getByRole('button', { name: '本年动态' })).toHaveCount(0)
      await expect(page.getByRole('button', { name: '跨年份对照' })).toHaveCount(0)

      await page.locator('.year-nav-item', { hasText: String(firstYear) }).first().click()
      const firstYearRows = page.locator('.timeline-item')
      await expect(firstYearRows).toHaveCount(2)
      await expect(firstYearRows.first().getByRole('button', { name: '查看报告' })).toBeVisible()
      await expect(firstYearRows.nth(1).getByRole('button', { name: '进入复盘' })).toBeVisible()

      await page.locator('.year-nav-item', { hasText: String(secondYear) }).first().click()
      const secondYearRows = page.locator('.timeline-item')
      await expect(secondYearRows).toHaveCount(1)
      await expect(secondYearRows.first().getByRole('button', { name: '查看报告' })).toBeVisible()
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
