import { expect, test } from '@playwright/test'
import { buildExamPath, createCredentials, deleteAccountByApi, getAccessToken, openLoginDialogFromProtectedGate, registerAccount } from './helpers/userSession'

test.describe.serial('个人资料科目切换 Edge 测试', () => {
  test('个人资料内可以切换到其他科目工作区', async ({ page, request }) => {
    const credentials = createCredentials('profile_exam_user', '科目切换员')
    let token = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await openLoginDialogFromProtectedGate(page)
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await expect(avatarDialog.getByText('切换科目')).toBeVisible()

      await avatarDialog.getByRole('button', { name: '切换科目' }).click()
      await expect(page).toHaveURL(/\/exam-select\?redirect=\/mock-exam\?year=\d+/)
      await page.getByRole('button', { name: /396 经综/ }).click()
      await expect(page).toHaveURL(/\/mock-exam\?(?:exam=396(?:&year=\d+)?|year=\d+&exam=396)$/)
      await expect(page.getByLabel('396 经综真题墙')).toBeVisible()
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
