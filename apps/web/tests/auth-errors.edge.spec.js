import { expect, test } from '@playwright/test'

async function openLoginDialog(page) {
  await page.goto('/')
  await page.getByRole('button', { name: '登录', exact: true }).click()
  const loginDialog = page.getByRole('dialog', { name: '登录' })
  await expect(loginDialog).toBeVisible()
  return loginDialog
}

async function openForgotPasswordDialog(page) {
  const loginDialog = await openLoginDialog(page)
  await loginDialog.getByRole('link', { name: '忘记密码？' }).click()
  const forgotDialog = page.getByRole('dialog', { name: '重置密码' })
  await expect(forgotDialog).toBeVisible()
  await expect(page.getByRole('dialog', { name: '登录' })).toHaveCount(0)
  return forgotDialog
}

async function expectNoAuthSession(page) {
  await expect
    .poll(() => page.evaluate(() => sessionStorage.getItem('auth.session.v1')))
    .toBeNull()
}

test.describe.serial('认证错误态 Edge 测试', () => {
  test('登录失败时会在登录弹窗内显示后端错误且不会写入会话', async ({ page }) => {
    await page.route('**/api/v1/auth/login', async (route) => {
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '账号或密码错误' })
      })
    })

    const loginDialog = await openLoginDialog(page)
    await loginDialog.getByPlaceholder('请输入账号').fill('auth_error_user')
    await loginDialog.getByPlaceholder('请输入密码').fill('wrong-password')
    await loginDialog.getByRole('button', { name: '登录', exact: true }).click()

    await expect(loginDialog).toBeVisible()
    await expect(loginDialog.getByText('账号或密码错误')).toBeVisible()
    await expectNoAuthSession(page)
  })

  test('注册冲突时会停留在注册弹窗并显示后端错误', async ({ page }) => {
    await page.route('**/api/v1/auth/register', async (route) => {
      await route.fulfill({
        status: 409,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '账号已存在' })
      })
    })

    const loginDialog = await openLoginDialog(page)
    await loginDialog.getByText('立即注册').click()

    const registerDialog = page.getByRole('dialog', { name: '注册' })
    await expect(registerDialog).toBeVisible()
    await registerDialog.getByPlaceholder('请输入账号').fill('existing_user')
    await registerDialog.getByPlaceholder('请输入密码').fill('Pw123456!')
    await registerDialog.getByPlaceholder('请再次输入密码').fill('Pw123456!')
    await registerDialog.getByRole('button', { name: '注册并登录' }).click()

    await expect(registerDialog).toBeVisible()
    await expect(registerDialog.getByText('账号已存在')).toBeVisible()
    await expect(page.getByRole('dialog', { name: '登录' })).toHaveCount(0)
    await expectNoAuthSession(page)
  })

  test('获取验证码失败时会停留在重置密码弹窗并显示后端错误', async ({ page }) => {
    await page.route('**/api/v1/auth/request-reset-code', async (route) => {
      await route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '验证码服务暂时不可用' })
      })
    })

    const forgotDialog = await openForgotPasswordDialog(page)
    await forgotDialog.getByPlaceholder('请输入账号').fill('reset_user')
    await forgotDialog.getByRole('button', { name: '获取验证码' }).click()

    await expect(forgotDialog).toBeVisible()
    await expect(forgotDialog.getByText('验证码服务暂时不可用')).toBeVisible()
    await expect(forgotDialog.getByText('验证码已生成')).toHaveCount(0)
    await expect(page.getByRole('dialog', { name: '登录' })).toHaveCount(0)
    await expectNoAuthSession(page)
  })

  test('重置密码失败时会停留在重置密码弹窗并显示后端错误', async ({ page }) => {
    await page.route('**/api/v1/auth/request-reset-code', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          message: '验证码已生成',
          devCode: '123456',
          expiresInSeconds: 300
        })
      })
    })

    await page.route('**/api/v1/auth/reset-password', async (route) => {
      await route.fulfill({
        status: 400,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '验证码错误或已过期' })
      })
    })

    const forgotDialog = await openForgotPasswordDialog(page)
    await forgotDialog.getByPlaceholder('请输入账号').fill('reset_user')
    await forgotDialog.getByRole('button', { name: '获取验证码' }).click()
    await expect(forgotDialog.getByText('验证码已生成')).toBeVisible()
    await expect(forgotDialog.getByText('开发环境验证码：123456')).toBeVisible()

    await forgotDialog.getByPlaceholder('请输入 6 位验证码').fill('123456')
    await forgotDialog.getByPlaceholder('请输入新密码').fill('Pw654321!')
    await forgotDialog.getByPlaceholder('请再次输入新密码').fill('Pw654321!')
    await forgotDialog.getByRole('button', { name: '重置密码' }).click()

    await expect(forgotDialog).toBeVisible()
    await expect(forgotDialog.getByText('验证码错误或已过期')).toBeVisible()
    await expect(page.getByRole('dialog', { name: '登录' })).toHaveCount(0)
    await expectNoAuthSession(page)
  })
})
