import { expect, test } from '@playwright/test'
import {
  BACKEND_BASE_URL,
  buildExamApiPath,
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  getChoiceFixture,
  openLoginDialogFromProtectedGate,
  registerAccountByApi,
  writeAuthSessionToPage
} from './helpers/userSession'

test.describe.serial('移动端 Chromium 冒烟', () => {
  test('模考首页在移动端可正常展示', async ({ page }) => {
    await page.goto(buildExamPath('/mock-exam'))
    await expect(page.locator('.segmented-nav')).toBeVisible()
    await expect(page.locator('.app-header')).toBeVisible()
    await expect(page.getByRole('heading', { name: '登录后继续前往当前页面' })).toBeVisible()
  })

  test('移动端受限能力会通过主导航进入登录门禁并可打开登录', async ({ page }) => {
    await page.goto(buildExamPath('/mock-exam'))
    const wrongBookButton = page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true })
    await wrongBookButton.scrollIntoViewIfNeeded()
    await wrongBookButton.click()

    await expect(page).toHaveURL(/\/wrong-book(?:\?.*)?$/)
    const loginDialog = await openLoginDialogFromProtectedGate(page)
    await loginDialog.locator('button.close-btn').click()
    await expect(loginDialog).toHaveCount(0)
  })

  test('移动端登录后可以进入错题复盘业务流', async ({ page, request }) => {
    const credentials = createCredentials('mobile_wrong_book_user', '移动复盘员')
    const { question } = await getChoiceFixture(request)
    const authPayload = await registerAccountByApi(request, credentials)

    try {
      const addResponse = await request.fetch(
        `${BACKEND_BASE_URL}${buildExamApiPath(`/api/v1/wrong-book/${question.questionUid}`, { count: 1 })}`,
        {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${authPayload.accessToken}`
        }
        }
      )
      expect(addResponse.ok()).toBeTruthy()

      await writeAuthSessionToPage(page, authPayload, '/wrong-book')
      await page.goto(buildExamPath('/wrong-book'))
      await expect(page.locator('.wrong-book-page')).toBeVisible()

      const wrongBookItem = page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` }).first()
      await expect(wrongBookItem).toBeVisible()
      await wrongBookItem.getByRole('button', { name: '复盘本题' }).click()

      await expect(page.locator('.wrong-book-review-view')).toBeVisible()
      await expect(page.locator('.wrong-book-review-workspace')).toBeVisible()
    } finally {
      await deleteAccountByApi(request, authPayload.accessToken, credentials.password).catch(() => {})
    }
  })
})
