import { expect, test } from '@playwright/test'

test.describe.serial('题库工作区导航 Edge 测试', () => {
  test('题库会直接进入专项视图', async ({ page }) => {
    await page.goto('/')

    await expect(page.locator('.segmented-nav').getByRole('button', { name: '题库', exact: true })).toHaveClass(/active/)
    await expect(page.locator('.special-layout')).toBeVisible()
    await expect(page.locator('.guide-panel')).toBeVisible()
    await expect(page.locator('.content-mode-switch').getByRole('button', { name: '知识点讲解' })).toHaveClass(/active/)
  })

  test('整卷模拟提升到顶层入口，游客点击会触发登录', async ({ page }) => {
    await page.goto('/')

    await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
    await expect(page.getByRole('dialog', { name: '登录' })).toBeVisible()
  })
})
