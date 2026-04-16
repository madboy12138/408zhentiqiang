import { expect, test } from '@playwright/test'
import {
  E2E_EXAM_CODE,
  buildExamApiPath,
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getExamChoiceOptionButton,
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
      await page.goto(buildExamPath('/mock-exam'))
      await page.getByRole('button', { name: '登录', exact: true }).click()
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
      const firstOptionKey = String(question.options?.[0]?.key || question.answer || '').toUpperCase()
      const retryOptionKey = String(
        question.options?.find((item) => String(item?.key || '').toUpperCase() !== firstOptionKey)?.key || firstOptionKey
      ).toUpperCase()

      await getExamChoiceOptionButton(page, firstOptionKey).click()
      await expect(page.locator('.save-status')).toContainText('保存作答失败，请稍后重试')

      await getExamChoiceOptionButton(page, retryOptionKey).click()
      await expect(page.locator('.save-status')).toContainText('已自动保存')

      await page.getByRole('button', { name: '交卷' }).click()
      await page.getByRole('dialog', { name: '确认交卷？' }).getByRole('button', { name: '交卷', exact: true }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()

      const historyPayload = await fetchAuthedJson(request, accessToken, buildExamApiPath('/api/v1/exams/history'))
      const latestSessionId = Number(historyPayload?.items?.[0]?.id || 0)
      expect(latestSessionId).toBeGreaterThan(0)

      const detailPayload = await fetchAuthedJson(
        request,
        accessToken,
        buildExamApiPath(`/api/v1/exams/sessions/${latestSessionId}`)
      )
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

  test('模考首页聚合接口失败时，显示统一错误并保留年份入口', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_state_user', '状态员')
    const { year } = await getChoiceFixture(request)

    await page.goto(buildExamPath('/mock-exam'))
    await page.getByRole('button', { name: '登录', exact: true }).click()
    await registerAccount(page, credentials)

    const token = await getAccessToken(page)
    expect(token).toBeTruthy()

    const firstSession = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
      method: 'POST',
      data: JSON.stringify({
        examCode: E2E_EXAM_CODE,
        mode: 'year_full',
        year
      }),
      headers: { 'Content-Type': 'application/json' }
    })
    await fetchAuthedJson(request, token, buildExamApiPath(`/api/v1/exams/sessions/${firstSession.session.id}/submit`), {
      method: 'POST'
    })
    markExamSessionReviewedInBackend(firstSession.session.id)

    const secondSession = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
      method: 'POST',
      data: JSON.stringify({
        examCode: E2E_EXAM_CODE,
        mode: 'year_full',
        year
      }),
      headers: { 'Content-Type': 'application/json' }
    })
    expect(Number(secondSession?.session?.id || 0)).toBeGreaterThan(0)

    await page.route('**/api/v1/exams/landing**', async (route) => {
      await route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '模考首页暂时不可用' })
      })
    })

    await page.goto(buildExamPath('/mock-exam'))
    await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
    const yearCard = page.locator('.year-nav-item', { hasText: String(year) }).first()
    await yearCard.click()
    await expect(yearCard).toHaveClass(/active/)

    await expect(page.getByText('数据看板暂时不可用').first()).toBeVisible()
    await expect(page.getByText('模考首页暂时不可用').first()).toBeVisible()
    await expect(page.getByText('年份记录暂时不可用').first()).toBeVisible()

    await deleteAccountByApi(request, token, credentials.password)
  })
})
