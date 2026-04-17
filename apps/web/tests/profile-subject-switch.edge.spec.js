import { expect, test } from '@playwright/test'
import { buildExamPath, createCredentials, deleteAccountByApi, getAccessToken, openLoginDialogFromProtectedGate, registerAccount } from './helpers/userSession'

test.describe.serial('学习流科目切换 Edge 测试', () => {
  test('顶栏保留切科入口，个人资料内不再暴露切科按钮', async ({ page, request }) => {
    const credentials = createCredentials('profile_exam_user', '科目切换员')
    let token = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await openLoginDialogFromProtectedGate(page)
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')

      const topbarSwitchButton = page.locator('.topbar .current-exam-link')
      await expect(topbarSwitchButton).toBeVisible()
      await expect(topbarSwitchButton).toHaveAttribute('title', /当前科目/)

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await expect(avatarDialog.locator('.current-exam-link')).toHaveCount(0)
      await avatarDialog.getByRole('button', { name: '关闭' }).click()

      await topbarSwitchButton.click()
      await expect(page).toHaveURL(/\/exam-select\?redirect=\/mock-exam\?exam=408(?:%26|&)year=\d+/)
      await page
        .locator('.exam-card')
        .filter({ hasText: '396 经综' })
        .getByRole('button', { name: '进入', exact: true })
        .click()
      await expect(page).toHaveURL(/\/mock-exam\?(?:exam=396(?:&year=\d+)?|year=\d+&exam=396)$/)
      await expect(page.getByLabel('396 经综真题墙')).toBeVisible()
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
