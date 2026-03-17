import { expect, test } from '@playwright/test'

test.describe.serial('刷题工作区导航 Edge 测试', () => {
  test('年份真题和专项刷题在同一工作区内切换', async ({ page }) => {
    await page.goto('/')

    await expect(page.locator('.segmented-nav').getByRole('button', { name: '刷题', exact: true })).toHaveClass(/active/)
    await expect(page.getByRole('tab', { name: '年份真题' })).toBeVisible()
    await expect(page.getByRole('tab', { name: '专项刷题' })).toBeVisible()
    await expect(page.locator('.question-panel')).toBeVisible()

    await page.getByRole('tab', { name: '专项刷题' }).click()
    await expect(page.locator('.special-layout')).toBeVisible()
    await expect(page.getByText('知识点目录')).toBeVisible()
    await expect(page.locator('.guide-panel')).toBeVisible()
    await expect(page.locator('.content-mode-switch').getByRole('button', { name: '知识点讲解' })).toHaveClass(/active/)

    await page.getByRole('tab', { name: '年份真题' }).click()
    await expect(page.locator('.question-panel')).toBeVisible()
  })
})
