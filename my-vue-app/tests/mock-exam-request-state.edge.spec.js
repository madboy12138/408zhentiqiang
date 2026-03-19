import { expect, test } from '@playwright/test'
import {
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  registerAccount
} from './helpers/userSession'

test.describe.serial('Edge 模拟考试请求状态', () => {
  test('统计接口失败时，继续考试和历史记录仍然可用', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_state_user', '状态员')
    const { year } = await getChoiceFixture(request)

    await page.goto('/')
    await page.getByRole('button', { name: '登录' }).click()
    await registerAccount(page, credentials)

    const token = await getAccessToken(page)
    expect(token).toBeTruthy()

    const firstSession = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
      method: 'POST',
      data: JSON.stringify({
        mode: 'year_full',
        year,
        durationMinutes: 180
      }),
      headers: { 'Content-Type': 'application/json' }
    })
    await fetchAuthedJson(request, token, `/api/v1/exams/sessions/${firstSession.session.id}/submit`, {
      method: 'POST'
    })

    const secondSession = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
      method: 'POST',
      data: JSON.stringify({
        mode: 'year_full',
        year,
        durationMinutes: 180
      }),
      headers: { 'Content-Type': 'application/json' }
    })
    expect(Number(secondSession?.session?.id || 0)).toBeGreaterThan(0)

    await page.route('**/api/v1/exams/stats/yearly', async (route) => {
      await route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '考试统计暂时不可用' })
      })
    })

    await page.goto('/')
    await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()

    await expect(page.locator('.current-session-card')).toContainText(`${year} 年整卷模拟`)
    await expect(page.locator('.current-session-card')).toContainText('继续考试')
    await expect(page.getByText('推荐行动').first()).toBeVisible()
    await page.getByRole('button', { name: '年份表现' }).click()
    await expect(page.getByText('年份成绩墙暂时不可用').first()).toBeVisible()
    await page.getByRole('button', { name: '历史记录' }).click()
    await expect(page.locator('.history-item').first()).toContainText(`${year} 年整卷模拟`)

    await deleteAccountByApi(request, token, credentials.password)
  })
})
