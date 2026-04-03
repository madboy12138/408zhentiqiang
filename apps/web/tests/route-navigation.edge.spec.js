import { expect, test } from '@playwright/test'
import {
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  registerAccount
} from './helpers/userSession'

test.describe.serial('路由化学习端 Edge 测试', () => {
  test('未登录访问受限路由会拉起登录并在登录后回跳', async ({ page, request }) => {
    const credentials = createCredentials('route_guard_user', '路由守卫员')
    let token = ''

    try {
      await page.goto('/wrong-book/review')
      await expect(page).toHaveURL(/\/practice$/)

      const loginDialog = page.getByRole('dialog', { name: '登录' })
      await expect(loginDialog).toBeVisible()

      await registerAccount(page, credentials)
      await expect(page).toHaveURL(/\/wrong-book\/review$/)
      await expect(page.locator('.wrong-book-review-view')).toBeVisible()

      token = await getAccessToken(page)
      expect(token).not.toBe('')
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('模考子流程支持地址直达和前进后退', async ({ page, request }) => {
    const credentials = createCredentials('route_exam_user', '路由模考员')
    let token = ''

    try {
      const { year } = await getChoiceFixture(request)

      await page.goto('/practice')
      await page.getByRole('button', { name: '登录' }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')

      const createPayload = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
        method: 'POST',
        data: JSON.stringify({
          year,
          durationMinutes: 180
        }),
        headers: {
          'Content-Type': 'application/json'
        }
      })
      const sessionId = Number(createPayload?.session?.id || 0)
      expect(sessionId).toBeGreaterThan(0)

      await page.goto(`/mock-exam/session/${sessionId}`)
      await expect(page.locator('.exam-shell')).toBeVisible()

      await fetchAuthedJson(request, token, `/api/v1/exams/sessions/${sessionId}/submit`, {
        method: 'POST',
        data: JSON.stringify({}),
        headers: {
          'Content-Type': 'application/json'
        }
      })

      await page.goto(`/mock-exam/result/${sessionId}?year=${year}`)
      await expect(page.locator('.exam-result-view')).toBeVisible()
      await expect(page.getByText('真题模考结果')).toBeVisible()

      await page.goto(`/mock-exam/review/${sessionId}?scope=all&from=result&year=${year}`)
      await expect(page.locator('.exam-review-view')).toBeVisible()

      await page.goBack()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/result/${sessionId}\\?year=${year}$`))
      await expect(page.locator('.exam-result-view')).toBeVisible()

      await page.goForward()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/review/${sessionId}\\?scope=all&from=result&year=${year}$`))
      await expect(page.locator('.exam-review-view')).toBeVisible()
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('受保护路由上的删号会立即收口到题库公开页', async ({ page, request }) => {
    const credentials = createCredentials('route_delete_user', '删号收口员')
    let token = ''

    try {
      await page.goto('/practice')
      await page.getByRole('button', { name: '登录' }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')

      await page.goto('/wrong-book')
      await expect(page.locator('.wrong-book-page')).toBeVisible()

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await avatarDialog.getByRole('button', { name: '注销账号' }).click()
      await avatarDialog.getByPlaceholder('请输入登录密码').fill(credentials.password)
      await avatarDialog.getByRole('button', { name: '确认注销账号' }).click()

      await expect(page).toHaveURL(/\/practice$/)
      await expect(page.getByRole('button', { name: '登录' })).toBeVisible()
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
