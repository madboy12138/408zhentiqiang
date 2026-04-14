import { expect, test } from '@playwright/test'
import {
  E2E_EXAM_CODE,
  buildExamApiPath,
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  openLoginDialogFromProtectedGate,
  registerAccount,
  registerAccountByApi,
  writeAuthSessionToPage
} from './helpers/userSession'

test.describe.serial('路由化学习端 Edge 测试', () => {
  test('未登录访问受限路由会保留目标页并通过门禁登录', async ({ page, request }) => {
    const credentials = createCredentials('route_guard_user', '路由守卫员')
    let token = ''

    try {
      await page.goto(buildExamPath('/wrong-book/review'))
      await expect(page).toHaveURL(/\/wrong-book\/review(?:\?.*)?$/)
      await openLoginDialogFromProtectedGate(page)

      await registerAccount(page, credentials)
      await expect(page).toHaveURL(/\/wrong-book\/review(?:\?.*)?$/)
      await expect(page.locator('.wrong-book-review-view')).toBeVisible()

      token = await getAccessToken(page)
      expect(token).not.toBe('')
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('旧 /practice 地址会重定向到模考首页', async ({ page }) => {
    await page.goto(buildExamPath('/practice'))
    await expect(page).toHaveURL(new RegExp(`/mock-exam\\?exam=${E2E_EXAM_CODE}$`))
    await expect(page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true })).toHaveClass(/active/)
    await expect(page.getByRole('heading', { name: '登录后继续前往当前页面' })).toBeVisible()
  })

  test('模考子流程支持地址直达和前进后退', async ({ page, request }) => {
    const credentials = createCredentials('route_exam_user', '路由模考员')
    let token = ''

    try {
      const { year } = await getChoiceFixture(request)

      await page.goto(buildExamPath('/mock-exam'))
      await openLoginDialogFromProtectedGate(page)
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')

      const createPayload = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
        method: 'POST',
        data: JSON.stringify({
          examCode: E2E_EXAM_CODE,
          mode: 'year_full',
          year
        }),
        headers: {
          'Content-Type': 'application/json'
        }
      })
      const sessionId = Number(createPayload?.session?.id || 0)
      expect(sessionId).toBeGreaterThan(0)

      await page.goto(buildExamPath(`/mock-exam/session/${sessionId}`))
      await expect(page.locator('.exam-shell')).toBeVisible()

      await fetchAuthedJson(request, token, buildExamApiPath(`/api/v1/exams/sessions/${sessionId}/submit`), {
        method: 'POST',
        data: JSON.stringify({}),
        headers: {
          'Content-Type': 'application/json'
        }
      })

      await page.goto(buildExamPath(`/mock-exam/result/${sessionId}?year=${year}`))
      await expect(page.locator('.exam-result-view')).toBeVisible()

      await page.goto(buildExamPath(`/mock-exam/review/${sessionId}?scope=all&from=result&year=${year}`))
      await expect(page.locator('.exam-review-view')).toBeVisible()

      await page.goBack()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/result/${sessionId}\\?.*year=${year}.*$`))
      await expect(page.locator('.exam-result-view')).toBeVisible()

      await page.goForward()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/review/${sessionId}\\?.*scope=all.*from=result.*year=${year}.*$`))
      await expect(page.locator('.exam-review-view')).toBeVisible()
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('错题复盘入口仍可正常进入', async ({ page, request }) => {
    const credentials = createCredentials('route_wrong_book_user', '错题路由员')
    const authPayload = await registerAccountByApi(request, credentials)

    try {
      await writeAuthSessionToPage(page, authPayload, '/wrong-book')
      await page.goto(buildExamPath('/wrong-book'))
      await expect(page.locator('.wrong-book-page')).toBeVisible()
      await expect(page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true })).toHaveClass(/active/)
    } finally {
      await deleteAccountByApi(request, authPayload.accessToken, credentials.password).catch(() => {})
    }
  })
})
