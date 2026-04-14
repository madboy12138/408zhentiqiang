import { expect, test } from '@playwright/test'
import { openLoginDialogFromProtectedGate } from './helpers/userSession'

test.describe('迎宾页 Edge', () => {
  test('首页展示迎宾首屏并隐藏工作区主导航', async ({ page }) => {
    await page.goto('/')

    await expect(page.getByRole('heading', { name: '选择你的专属备考阵地' })).toBeVisible()
    await expect(page.locator('.exam-card')).toHaveCount(3)
    await expect(page.locator('.segmented-nav')).toHaveCount(0)
    await expect(page.locator('.welcome-view')).toContainText('408 计科')
    await expect(page.locator('.welcome-view')).toContainText('396 经综')
    await expect(page.locator('.welcome-view')).toContainText('333 教综')
  })

  test('选择考试后进入带 exam query 的工作区', async ({ page }) => {
    await page.goto('/')

    await page.locator('.exam-card').filter({ hasText: '333 教综' }).click()
    await expect(page).toHaveURL(/\/mock-exam\?exam=333$/)
    await expect(page.locator('.brand-title')).toContainText('333 教综')
    await expect(page.locator('.footer')).toContainText('333 教综真题墙')
    await expect(page.getByRole('heading', { name: '登录后继续前往当前页面' })).toBeVisible()

    await openLoginDialogFromProtectedGate(page)
    await expect(page.getByRole('dialog', { name: '登录' })).toContainText('登录你的 333 教综账号')
  })
})
