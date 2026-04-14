import { expect, test } from '@playwright/test'
import { openLoginDialogFromProtectedGate } from './helpers/userSession'

test.describe('迎宾页 Edge', () => {
  test('首页展示迎宾首屏并隐藏工作区主导航', async ({ page }) => {
    await page.goto('/')

    await expect(page.getByRole('heading', { name: '选择你的专属备考阵地' })).toBeVisible()
    await expect(page.locator('.exam-card')).toHaveCount(4)
    await expect(page.locator('.segmented-nav')).toHaveCount(0)
    await expect(page.locator('.welcome-view')).toContainText('408 计科')
    await expect(page.locator('.welcome-view')).toContainText('396 经综')
    await expect(page.locator('.welcome-view')).toContainText('333 教综')
    await expect(page.locator('.welcome-view')).toContainText('199 管综')
    await expect(page.locator('.welcome-view')).toContainText('工学')
    await expect(page.locator('.welcome-view')).toContainText('经济学')
    await expect(page.locator('.welcome-view')).toContainText('教育学')
    await expect(page.locator('.welcome-view')).toContainText('管理学')
    await expect(page.getByPlaceholder('搜索科目代码或名称')).toBeVisible()
    await expect(page.locator('.welcome-view')).toHaveScreenshot('welcome-desktop-web.png', {
      animations: 'disabled',
      caret: 'hide'
    })
  })

  test('分类与搜索可以组合筛选卡片', async ({ page }) => {
    await page.goto('/')

    await page.locator('.welcome-category-tabs').getByRole('button', { name: '教育学' }).click()
    await expect(page.locator('.exam-card')).toHaveCount(1)
    await expect(page.locator('.exam-card')).toContainText('333 教综')

    await page.getByPlaceholder('搜索科目代码或名称').fill('199')
    await expect(page.locator('.exam-card')).toHaveCount(0)
    await expect(page.locator('.welcome-empty')).toContainText('没有找到匹配科目')

    await page.locator('.welcome-category-tabs').getByRole('button', { name: '全部' }).click()
    await expect(page.locator('.exam-card')).toHaveCount(1)
    await expect(page.locator('.exam-card')).toContainText('199 管综')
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
