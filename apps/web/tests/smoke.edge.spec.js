import { expect, test } from '@playwright/test'
import { buildExamPath, createCredentials, deleteAccountByApi, getAccessToken, openLoginDialogFromProtectedGate, registerAccount } from './helpers/userSession'

test.describe.serial('Edge 冒烟测试', () => {
  test('游客会进入模考首页，受限能力通过登录门禁拦截', async ({ page }) => {
    await page.goto(buildExamPath('/mock-exam'))
    await expect(page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true })).toHaveClass(/active/)
    await expect(page.getByRole('heading', { name: '登录后继续前往当前页面' })).toBeVisible()

    await page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true }).click()
    await expect(page).toHaveURL(/\/wrong-book(?:\?.*)?$/)
    const gateLoginDialog = await openLoginDialogFromProtectedGate(page)
    await gateLoginDialog.locator('button.close-btn').click()
    await expect(gateLoginDialog).toBeHidden()
  })

  test('登录后仍可进入模考首页并删除账号', async ({ page, request }) => {
    const credentials = createCredentials('edge_user', 'Edge测试员')
    let token = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await openLoginDialogFromProtectedGate(page)
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await avatarDialog.getByRole('button', { name: '注销账号' }).click()
      await avatarDialog.getByPlaceholder('请输入登录密码').fill(credentials.password)
      await avatarDialog.getByRole('button', { name: '确认注销账号' }).click()

      await expect(page.getByRole('button', { name: '登录', exact: true })).toBeVisible()
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
