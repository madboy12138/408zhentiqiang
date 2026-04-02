import { expect, test } from '@playwright/test'
import {
  BACKEND_BASE_URL,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  fetchJson,
  getAccessToken,
  getChoiceFixture,
  registerAccount
} from './helpers/userSession'
import { markExamSessionReviewedInBackend } from './helpers/examSession'

test.describe.serial('Edge 模拟考试请求状态', () => {
  test('作答自动保存失败后仍可继续考试，重试后以后一次答案为准', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_save_retry_user', '补保存员')
    const { year, question } = await getChoiceFixture(request)
    let accessToken = ''
    let failFirstSave = true

    try {
      await page.goto('/')
      await page.getByRole('button', { name: '登录' }).click()
      await registerAccount(page, credentials)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await page.route(/\/api\/v1\/exams\/sessions\/\d+\/answers\/.+$/, async (route) => {
        if (failFirstSave) {
          failFirstSave = false
          await route.fulfill({
            status: 500,
            contentType: 'application/json',
            body: JSON.stringify({ detail: '保存作答失败，请稍后重试' })
          })
          return
        }
        await route.continue()
      })

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await page.locator('.year-nav-item', { hasText: String(year) }).first().click()
      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${year} 年模考`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()

      await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
      await page.locator('.exam-option-btn').first().click()
      await expect(page.locator('.save-status')).toContainText('保存作答失败，请稍后重试')

      const retryOption = page.locator('.exam-option-btn').nth(1)
      const retryOptionKey = await retryOption.textContent().then((text) => String(text || '').trim().charAt(0).toUpperCase())
      await retryOption.click()
      await expect(page.locator('.save-status')).toContainText('已自动保存')

      await page.getByRole('button', { name: '交卷' }).click()
      await page.getByRole('button', { name: '确认交卷' }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()

      const historyPayload = await fetchAuthedJson(request, accessToken, '/api/v1/exams/history')
      const latestSessionId = Number(historyPayload?.items?.[0]?.id || 0)
      expect(latestSessionId).toBeGreaterThan(0)

      const detailPayload = await fetchAuthedJson(request, accessToken, `/api/v1/exams/sessions/${latestSessionId}`)
      const savedAnswer = Array.isArray(detailPayload?.answers)
        ? detailPayload.answers.find((item) => item.questionUid === question.questionUid)
        : null
      expect(savedAnswer?.selectedOption).toBeTruthy()
      expect(savedAnswer?.selectedOption).toBe(retryOptionKey)
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })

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
    markExamSessionReviewedInBackend(firstSession.session.id)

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
    await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
    const yearCard = page.locator('.year-nav-item', { hasText: String(year) }).first()
    await yearCard.click()
    await expect(yearCard).toHaveClass(/active/)

    await expect(page.locator('.hero-copy h2')).toHaveText(`${year} 年真题模拟`)
    await expect(page.locator('.hero-banner')).toContainText(`${year} 年模考仍在进行中`)
    await expect(page.locator('.hero-banner').getByRole('button', { name: '继续当前模考', exact: true })).toBeVisible()
    await expect(page.getByText('数据看板暂时不可用').first()).toBeVisible()
    await expect(page.locator('.timeline-item')).toHaveCount(1)
    await expect(page.locator('.timeline-item').first()).toContainText('真题模考')
    await expect(page.locator('.timeline-item').first()).toContainText('查看报告')
    await expect(page.locator('.timeline-item').first()).toContainText('重新复盘')

    await deleteAccountByApi(request, token, credentials.password)
  })
})
