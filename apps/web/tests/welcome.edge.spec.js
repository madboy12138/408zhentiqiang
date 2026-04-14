import { expect, test } from '@playwright/test'

test.describe('迎宾页 Edge', () => {
  test('首页展示迎宾首屏并隐藏工作区主导航', async ({ page }) => {
    await page.goto('/')

    await expect(page.getByRole('heading', { name: '选择你的专属备考阵地' })).toBeVisible()
    await expect(page.locator('.exam-card')).toHaveCount(2)
    await expect(page.locator('.segmented-nav')).toHaveCount(0)
    await expect(page.locator('.welcome-view')).toHaveScreenshot('welcome-desktop.png', {
      animations: 'disabled',
      caret: 'hide'
    })
  })

  test('选择考试后进入带 exam query 的工作区', async ({ page }) => {
    await page.goto('/')

    await page.locator('.exam-card').filter({ hasText: '396 经综' }).click()
    await expect(page).toHaveURL(/\/practice\?exam=396$/)
    await expect(page.locator('.brand-title')).toContainText('396 经综')
    await expect(page.locator('.footer')).toContainText('396 经综真题墙')

    await page.getByRole('button', { name: '登录' }).click()
    await expect(page.getByRole('dialog', { name: '登录' })).toContainText('登录你的 396 经综账号')
  })
})
