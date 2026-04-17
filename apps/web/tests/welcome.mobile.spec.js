import { expect, test } from '@playwright/test'

test.describe('迎宾页移动端 Chromium', () => {
  test('移动端首屏保持单列卡片与可读排版', async ({ page }) => {
    await page.goto('/')

    await expect(page.getByRole('heading', { name: '选择考试科目' })).toBeVisible()
    await expect(page.locator('.welcome-controls')).toContainText('专业课')
    await expect(page.locator('.welcome-controls')).toContainText('公共课')
    await expect(page.getByPlaceholder('搜索科目代码、名称或别名')).toBeVisible()
    await expect(page.locator('.welcome-grid-cards')).toHaveScreenshot('welcome-mobile-cards.png', {
      animations: 'disabled',
      caret: 'hide'
    })

    const cards = page.locator('.exam-card')
    const firstBox = await cards.nth(0).boundingBox()
    const secondBox = await cards.nth(1).boundingBox()

    expect(firstBox).toBeTruthy()
    expect(secondBox).toBeTruthy()
    expect(secondBox.y).toBeGreaterThan(firstBox.y + firstBox.height - 8)
    expect(Math.abs(firstBox.width - secondBox.width)).toBeLessThan(4)
  })
})
