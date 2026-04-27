import { expect, test } from '@playwright/test'
import { createCredentials, deleteAccountByApi, getAccessToken, registerAccount } from './helpers/userSession'

const VALID_PNG_BUFFER = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4////fwAJ+wP9KobjigAAAABJRU5ErkJggg==',
  'base64'
)

async function openLoginDialog(page) {
  await page.goto('/')
  await page.getByRole('button', { name: /点击登录学习助手/ }).click()
  await expect(page.getByRole('dialog', { name: '登录' })).toBeVisible()
}

async function fillLoginForm(dialog, { account, password }) {
  await dialog.getByPlaceholder('请输入账号').fill(account)
  await dialog.getByPlaceholder('请输入密码').fill(password)
}

async function submitLoginForm(dialog) {
  await dialog.getByRole('button', { name: /^(继续|登录)$/ }).click()
}

test.describe.serial('账号恢复与资料体验 Edge 测试', () => {
  test('忘记密码后可以回到登录并用新密码登录，旧密码失效', async ({ page, request }) => {
    const credentials = createCredentials('recovery_user', '找回测试员')
    const updatedPassword = `${credentials.password}_new`
    let cleanupToken = ''
    let cleanupPassword = credentials.password

    try {
      await openLoginDialog(page)
      await registerAccount(page, credentials)

      cleanupToken = await getAccessToken(page)
      expect(cleanupToken).not.toBe('')

      await page.locator('.account-dock .dock-trigger').click()
      await page.getByRole('menuitem', { name: /退出登录/ }).click()
      await expect(page.getByRole('button', { name: /点击登录学习助手/ })).toBeVisible()

      await page.getByRole('button', { name: /点击登录学习助手/ }).click()
      const loginDialog = page.getByRole('dialog', { name: '登录' })
      await expect(loginDialog).toBeVisible()
      await loginDialog.getByRole('link', { name: '忘记密码？' }).click()

      const forgotDialog = page.getByRole('dialog', { name: '重置密码' })
      await expect(forgotDialog).toBeVisible()

      await forgotDialog.getByPlaceholder('请输入账号').fill(credentials.account)
      await forgotDialog.getByRole('button', { name: '获取验证码' }).click()
      await expect(forgotDialog.getByText('验证码已生成')).toBeVisible()

      const devCodeText = await forgotDialog.locator('.dev-code-tip').textContent()
      const resetCodeMatch = String(devCodeText || '').match(/(\d{6})/)
      expect(resetCodeMatch?.[1]).toBeTruthy()

      await forgotDialog.getByPlaceholder('请输入 6 位验证码').fill(resetCodeMatch[1])
      await forgotDialog.getByPlaceholder('请输入新密码').fill(updatedPassword)
      await forgotDialog.getByPlaceholder('请再次输入新密码').fill(updatedPassword)
      await forgotDialog.getByRole('button', { name: '重置密码' }).click()

      await expect(forgotDialog).toBeHidden()
      await expect(loginDialog).toBeVisible()

      await fillLoginForm(loginDialog, {
        account: credentials.account,
        password: credentials.password
      })
      await submitLoginForm(loginDialog)
      await expect(loginDialog.getByText('账号或密码错误')).toBeVisible()

      await fillLoginForm(loginDialog, {
        account: credentials.account,
        password: updatedPassword
      })
      await submitLoginForm(loginDialog)

      await expect(loginDialog).toBeHidden()
      await expect(page.locator('.account-dock .trigger-text .primary')).toContainText(credentials.nickname)
      cleanupPassword = updatedPassword
    } finally {
      if (cleanupToken) {
        await deleteAccountByApi(request, cleanupToken, cleanupPassword).catch(() => {})
      }
    }
  })

  test('头像上传成功后会即时生效，上传失败时会给出明确提示', async ({ page, request }) => {
    const credentials = createCredentials('avatar_user', '头像测试员')
    let accessToken = ''

    try {
      await openLoginDialog(page)
      await registerAccount(page, credentials)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await page.locator('.account-dock .dock-trigger').click()
      await page.getByRole('menuitem', { name: /账号设置/ }).click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()

      const fileInput = avatarDialog.locator('.hidden-file-input')
      await fileInput.setInputFiles({
        name: 'avatar.png',
        mimeType: 'image/png',
        buffer: VALID_PNG_BUFFER
      })

      await expect(avatarDialog.getByText('头像已上传并保存')).toBeVisible()
      await expect
        .poll(async () => await page.locator('.account-dock .avatar img').getAttribute('src'))
        .toContain('/uploads/avatars/')

      await fileInput.setInputFiles({
        name: 'avatar.txt',
        mimeType: 'text/plain',
        buffer: Buffer.from('not-an-image', 'utf-8')
      })

      await expect(avatarDialog.getByText('仅支持 PNG、JPG、WebP、GIF 图片')).toBeVisible()
      await expect(avatarDialog).toBeVisible()
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
