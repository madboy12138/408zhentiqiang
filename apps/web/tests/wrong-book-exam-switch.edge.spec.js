import { expect, test } from '@playwright/test'
import {
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  getAccessToken,
  openLoginDialogFromProtectedGate,
  registerAccount
} from './helpers/userSession'

test.describe.serial('WrongBook 页面的切科 redirect 链路', () => {
  test('已登录用户在 wrong-book 列表页切科后会回到 wrong-book 工作区并归一化无效 section', async ({ page, request }) => {
    const credentials = createCredentials('wrong_book_switch_user', '错题切科员')
    let token = ''

    try {
      await page.goto(buildExamPath('/wrong-book?section=ds'))
      await openLoginDialogFromProtectedGate(page)
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).toBeTruthy()

      await expect(page.locator('.wrong-book-page')).toBeVisible()

      const switchExamButton = page.getByRole('button', { name: '切换科目', exact: true })
      await expect(switchExamButton).toBeVisible()
      await expect(switchExamButton).toHaveAttribute('title', /当前考试/)

      await switchExamButton.click()
      await expect(page).toHaveURL(/\/exam-select\?redirect=/)

      const redirectTarget = await page.evaluate(() => new URL(window.location.href).searchParams.get('redirect') || '')
      expect(redirectTarget).toContain('/wrong-book')
      expect(redirectTarget).toContain('exam=408')
      expect(redirectTarget).toContain('section=ds')
      expect(redirectTarget).not.toContain('/mock-exam')

      await page
        .locator('.exam-card')
        .filter({ hasText: '396 经综' })
        .getByRole('button', { name: '进入', exact: true })
        .click()

      await expect(page.locator('.wrong-book-page')).toBeVisible()
      await expect(page).toHaveURL(/\/wrong-book\?exam=396(?:$|&)/)
      await expect(page.locator('.wrong-book-tab.active')).toContainText('全部')

      const finalSection = await page.evaluate(() => new URL(window.location.href).searchParams.get('section') || '')
      expect(finalSection).toBe('')
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
