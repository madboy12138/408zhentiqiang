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

const SUBJECT_LABELS = ['数据结构', '计算机组成原理', '操作系统', '计算机网络']

async function openFirstQuestion(page) {
  await page.goto(buildExamPath('/practice'))

  for (const label of SUBJECT_LABELS) {
    const chip = page.locator('.subject-switcher .subject-chip').filter({ hasText: label }).first()
    if (await chip.count()) {
      await chip.click()
    }
    const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
    await practiceButton.click()
    await expect(practiceButton).toHaveClass(/active/)
    if (await page.locator('.q-cell').count()) {
      break
    }
  }

  await page.locator('.q-cell').first().waitFor()
  await page.locator('.q-cell').first().click()
  await expect(page.locator('.drawer.open')).toBeVisible()
}

async function closeDrawer(page) {
  const closeButton = page.locator('.drawer .close-btn').last()
  await closeButton.click()
  await expect(page.locator('.drawer.open')).toBeHidden()
}

test.describe.serial('移动端 Chromium 冒烟', () => {
  test('practice 页面在移动端可打开并关闭题目抽屉', async ({ page }) => {
    await openFirstQuestion(page)
    await expect(page.locator('.drawer.open')).toBeVisible()

    await closeDrawer(page)
    await expect(page.locator('.segmented-nav')).toBeVisible()
  })

  test('移动端受限能力会通过主导航进入登录门禁并可打开登录', async ({ page }) => {
    await page.goto(buildExamPath('/practice'))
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
