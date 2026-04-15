import { expect, test } from '@playwright/test'
import { buildExamPath, createCredentials, deleteAccountByApi, getAccessToken, registerAccount } from './helpers/userSession'

async function openLoginDialog(page) {
  await page.goto(buildExamPath('/mock-exam'))
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await expect(page.getByRole('dialog', { name: '登录' })).toBeVisible()
}

test.describe.serial('登录续期 Edge 测试', () => {
  test('access token 失效后会使用 refresh token 自动续期', async ({ page, request }) => {
    const credentials = createCredentials('refresh_edge_user', '续期测试员')
    let cleanupToken = ''

    try {
      await openLoginDialog(page)
      await registerAccount(page, credentials)

      cleanupToken = await getAccessToken(page)
      expect(cleanupToken).not.toBe('')

      await page.evaluate(() => {
        const raw = sessionStorage.getItem('auth.session.v1')
        if (!raw) return
        const parsed = JSON.parse(raw)
        parsed.accessToken = 'expired-access-token'
        sessionStorage.setItem('auth.session.v1', JSON.stringify(parsed))
      })

      const refreshResponsePromise = page.waitForResponse((response) => {
        return response.url().includes('/api/v1/auth/refresh') && response.request().method() === 'POST'
      })

      await page.goto(buildExamPath('/mock-exam'))

      const refreshResponse = await refreshResponsePromise
      expect(refreshResponse.ok()).toBeTruthy()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await expect(avatarDialog.getByText('用户名')).toBeVisible()
      await expect(avatarDialog.getByText('当前备考科目：')).toBeVisible()
      await expect(avatarDialog.getByRole('button', { name: '保存资料' })).toBeVisible()
      await expect(avatarDialog.getByText('模考概览')).toHaveCount(0)

      const refreshedAccessToken = await getAccessToken(page)
      expect(refreshedAccessToken).not.toBe('')
      expect(refreshedAccessToken).not.toBe('expired-access-token')
      cleanupToken = refreshedAccessToken
    } finally {
      if (cleanupToken) {
        await deleteAccountByApi(request, cleanupToken, credentials.password).catch(() => {})
      }
    }
  })
})
