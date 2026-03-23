import { expect, test } from '@playwright/test'
import {
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  registerAccount
} from './helpers/userSession'

test.describe.serial('Edge 模拟考试', () => {
  test('游客点击模拟考试会触发登录', async ({ page }) => {
    await page.goto('/')
    await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
    await expect(page.getByRole('dialog', { name: '登录' })).toBeVisible()
  })

  test('登录后可以创建、恢复、交卷并查看历史', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_user', '考试员')
    const { year, question } = await getChoiceFixture(request)

    await page.goto('/')
    await page.getByRole('button', { name: '登录' }).click()
    await registerAccount(page, credentials)

    await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
    await expect(page.locator('.mock-exam-view')).toBeVisible()

    const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
    await expect(targetYearNavItem).toBeVisible()
    await targetYearNavItem.click()

    await page.locator('.hero-banner').getByRole('button', { name: `开始 ${year} 年模拟`, exact: true }).click()
    await expect(page.locator('.exam-shell')).toBeVisible()

    await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
    const optionIndex = Array.isArray(question.options)
      ? Math.max(
          question.options.findIndex((item) => String(item?.key || '').toUpperCase() === String(question.answer || '').toUpperCase()),
          0
        )
      : 0
    const targetOption = page.locator('.exam-option-btn').nth(optionIndex)
    await targetOption.click()
    await expect(page.locator('.save-status')).toContainText('已自动保存')
    const answeredCard = page.getByRole('button', { name: new RegExp(`第 ${question.questionId} 题.*已作答`) })
    await expect(answeredCard).toBeVisible()
    await expect(answeredCard).toHaveClass(/answered/)
    await expect(page.locator('.answer-card-legend')).toContainText('已作答')

    const token = await getAccessToken(page)
    expect(token).toBeTruthy()

    const currentPayload = await fetchAuthedJson(request, token, '/api/v1/exams/sessions/current')
    const sessionId = Number(currentPayload?.session?.id || 0)
    expect(sessionId).toBeGreaterThan(0)

    const detailPayload = await fetchAuthedJson(request, token, `/api/v1/exams/sessions/${sessionId}`)
    const savedAnswer = Array.isArray(detailPayload?.answers)
      ? detailPayload.answers.find((item) => item.questionUid === question.questionUid)
      : null
    expect(savedAnswer?.selectedOption).toBe(String(question.answer || '').toUpperCase())

    await page.locator('.exam-shell').getByRole('button', { name: '返回模拟考试首页' }).click()
    await expect(page.getByText('继续考试')).toBeVisible()

    await page.getByRole('button', { name: '继续考试' }).click()
    await expect(page.locator('.exam-shell')).toBeVisible()
    await expect(page.locator('.exam-option-btn.active')).toContainText(String(question.answer || '').toUpperCase())

    await page.getByRole('button', { name: '交卷' }).click()
    await expect(page.getByRole('dialog', { name: '确认交卷' })).toBeVisible()
    await page.getByRole('button', { name: '确认交卷' }).click()

    await expect(page.locator('.exam-result-view')).toBeVisible()
    await expect(page.getByText('模拟考试结果')).toBeVisible()
    await expect(page.getByText(`${year} 年整卷模拟`).first()).toBeVisible()

    const resultPayload = await fetchAuthedJson(request, token, `/api/v1/exams/sessions/${sessionId}/result`)
    expect(resultPayload?.session?.status).toBe('submitted')

    await page.getByRole('button', { name: '返回模拟考试首页', exact: true }).click()
    await expect(page.getByText(`${year} 年时间线`).first()).toBeVisible()
    await expect(page.locator('.timeline-item').first()).toContainText(String(year))

    const historyPayload = await fetchAuthedJson(request, token, '/api/v1/exams/history')
    expect(Array.isArray(historyPayload?.items)).toBeTruthy()
    expect(historyPayload.items.some((item) => Number(item?.id || 0) === sessionId)).toBeTruthy()

    await deleteAccountByApi(request, token, credentials.password)
  })
})
