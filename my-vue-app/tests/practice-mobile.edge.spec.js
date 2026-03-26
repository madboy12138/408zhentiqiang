import { expect, test } from '@playwright/test'

test.describe('题库工作区移动端适配 Edge 测试', () => {
  test.use({
    viewport: {
      width: 390,
      height: 844
    }
  })

  test('题库在手机宽度下会直接进入专项视图且保持可用', async ({ page }) => {
    await page.goto('/')

    await expect(page.locator('.special-layout')).toBeVisible()

    const specialModeFitsViewport = await page.evaluate(() => {
      const doc = document.documentElement
      return doc.scrollWidth <= doc.clientWidth
    })
    expect(specialModeFitsViewport).toBeTruthy()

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

    const endViewportFit = await page.evaluate(() => {
      const doc = document.documentElement
      return doc.scrollWidth <= doc.clientWidth
    })
    expect(endViewportFit).toBeTruthy()
  })

  test('移动端可通过讲解页末尾按钮进入练题矩阵', async ({ page }) => {
    await page.goto('/')

    const guidePanel = page.locator('.guide-panel')
    const ctaButton = guidePanel.getByRole('button', { name: /当前知识点已学完，去刷题测试/ })

    await expect(guidePanel).toContainText('讲师导读')
    await expect(guidePanel.locator('.guide-empty, .guide-content').first()).toBeVisible()
    await expect(guidePanel).not.toContainText('当前先展示系统导读')
    await expect(ctaButton).toBeVisible()
    await ctaButton.click()

    const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.q-grid, .empty-tip').first()).toBeVisible()
  })

  test('移动端在练题矩阵里点目录后会保持矩阵模式并自动收起目录', async ({ page }) => {
    await page.goto('/')

    const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
    await practiceButton.click()
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.q-grid, .empty-tip').first()).toBeVisible()

    await page.getByRole('button', { name: '目录' }).click()
    await expect(page.locator('.sidebar.mobile')).toHaveClass(/open/)

    await page.locator('.sidebar .chapter-main').first().click()
    await expect(page.locator('.sidebar.mobile')).not.toHaveClass(/open/)
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.guide-panel')).toHaveCount(0)
    await expect(page.locator('.q-grid, .empty-tip').first()).toBeVisible()
  })
})
