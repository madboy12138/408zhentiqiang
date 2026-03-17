import { expect, test } from '@playwright/test'

test.describe('刷题工作区移动端适配 Edge 测试', () => {
  test.use({
    viewport: {
      width: 390,
      height: 844
    }
  })

  test('年份面板与专项刷题在手机宽度下保持可用', async ({ page }) => {
    await page.goto('/')

    await expect(page.locator('.practice-panel')).toBeVisible()

    const yearModeFitsViewport = await page.evaluate(() => {
      const doc = document.documentElement
      return doc.scrollWidth <= doc.clientWidth
    })
    expect(yearModeFitsViewport).toBeTruthy()

    await page.getByRole('tab', { name: '专项刷题' }).click()

    await expect(page.locator('.special-layout')).toBeVisible()
    await expect(page.locator('.guide-panel')).toBeVisible()
    await expect(page.locator('.catalog-btn')).toBeVisible()
    await expect(page.locator('.content-mode-switch').getByRole('button', { name: '知识点讲解' })).toHaveClass(/active/)

    const catalogButtonMetrics = await page.locator('.catalog-btn').evaluate((node) => {
      const rect = node.getBoundingClientRect()
      return { width: rect.width, height: rect.height }
    })
    expect(catalogButtonMetrics.height).toBeGreaterThanOrEqual(36)

    await page.getByRole('button', { name: '目录' }).click()
    await expect(page.locator('.sidebar.mobile')).toHaveClass(/open/)
    await expect(page.locator('.sidebar-mask')).toBeVisible()

    const closeButtonMetrics = await page.locator('.sidebar-close').evaluate((node) => {
      const rect = node.getBoundingClientRect()
      return { width: rect.width, height: rect.height }
    })
    expect(closeButtonMetrics.height).toBeGreaterThanOrEqual(36)

    const sidebarMask = page.locator('.sidebar-mask')
    const maskBox = await sidebarMask.boundingBox()
    expect(maskBox).toBeTruthy()
    await page.mouse.click(maskBox.x + maskBox.width - 12, maskBox.y + 12)
    await expect(page.locator('.sidebar.mobile')).not.toHaveClass(/open/)

    const specialModeFitsViewport = await page.evaluate(() => {
      const doc = document.documentElement
      return doc.scrollWidth <= doc.clientWidth
    })
    expect(specialModeFitsViewport).toBeTruthy()
  })
})
