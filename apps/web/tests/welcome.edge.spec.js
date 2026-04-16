import { expect, test } from '@playwright/test'
import { openLoginDialogFromProtectedGate } from './helpers/userSession'

test.describe('迎宾页 Edge', () => {
  test('首页展示迎宾首屏并隐藏工作区主导航', async ({ page }) => {
    await page.goto('/')

    await expect(page.locator('.welcome-copy h1')).toHaveText('选择考试科目')
    await expect(page.locator('.exam-card')).toHaveCount(4)
    await expect(page.locator('.segmented-nav')).toHaveCount(0)
    await expect(page.locator('.welcome-view')).toContainText('408 计科')
    await expect(page.locator('.welcome-view')).toContainText('396 经综')
    await expect(page.locator('.welcome-view')).toContainText('333 教综')
    await expect(page.locator('.welcome-view')).toContainText('199 管综')
    await expect(page.locator('.welcome-view')).toContainText('我的科目')
    await expect(page.locator('.welcome-view')).toContainText('专业课')
    await expect(page.locator('.welcome-view')).toContainText('公共课')
    await expect(page.getByPlaceholder('搜索科目代码、名称或别名')).toBeVisible()

    const cards = page.locator('.exam-card')
    const firstBox = await cards.nth(0).boundingBox()
    const thirdBox = await cards.nth(2).boundingBox()
    const fourthBox = await cards.nth(3).boundingBox()

    expect(firstBox).toBeTruthy()
    expect(thirdBox).toBeTruthy()
    expect(fourthBox).toBeTruthy()
    expect(Math.abs(firstBox.y - thirdBox.y)).toBeLessThan(8)
    expect(fourthBox.y).toBeGreaterThan(firstBox.y + firstBox.height - 8)

    await expect(page.locator('.welcome-view')).toHaveScreenshot('welcome-desktop-web.png', {
      animations: 'disabled',
      caret: 'hide'
    })
  })

  test('我的科目为空时可以切换到专业课和公共课', async ({ page }) => {
    await page.goto('/')

    await page.locator('.welcome-category-tabs').getByRole('button', { name: '我的科目' }).click()
    await expect(page.locator('.welcome-empty')).toContainText('登录后可收藏科目')
    await expect(page.locator('.welcome-empty')).toContainText('登录后可将常用科目加入“我的科目”。')

    await page.locator('.welcome-empty-actions').getByRole('button', { name: '公共课' }).click()
    await expect(page.locator('.exam-card')).toHaveCount(3)
    await expect(page.locator('.exam-card').filter({ hasText: '301 数一' })).toHaveCount(1)

    await page.locator('.welcome-category-tabs').getByRole('button', { name: '我的科目' }).click()
    await page.locator('.welcome-empty-actions').getByRole('button', { name: '专业课' }).click()
    await expect(page.locator('.exam-card')).toHaveCount(4)
    await expect(page.locator('.exam-card').filter({ hasText: '408 计科' })).toHaveCount(1)
  })

  test('跨分类搜索只定位科目，不会直接跳转', async ({ page }) => {
    await page.goto('/')

    await page.getByPlaceholder('搜索科目代码、名称或别名').fill('199')
    const searchResult = page.locator('.search-result-item').filter({ hasText: '199 管综' })
    await expect(searchResult).toBeVisible()

    await searchResult.click()
    await expect(page).toHaveURL(/\/$/)
    await expect(page.locator('.exam-card').filter({ hasText: '199 管综' })).toContainText('已定位')
  })

  test('选择考试后进入带 exam query 的工作区', async ({ page }) => {
    await page.goto('/')

    const card = page.locator('.exam-card').filter({ hasText: '333 教综' })
    await card.getByRole('button', { name: '进入' }).click()
    await expect(page).toHaveURL(/\/mock-exam\?exam=333$/)
    await expect(page.locator('.brand-title')).toContainText('333 教综')
    await expect(page.locator('.footer')).toContainText('333 教综真题墙')
    await expect(page.getByRole('heading', { name: '登录后继续' })).toBeVisible()

    await openLoginDialogFromProtectedGate(page)
    await expect(page.getByRole('dialog', { name: '登录' })).toContainText('登录你的 333 教综账号')
  })
})
