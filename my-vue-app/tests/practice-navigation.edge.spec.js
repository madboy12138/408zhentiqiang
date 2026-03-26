import { expect, test } from '@playwright/test'

test.describe.serial('题库工作区导航 Edge 测试', () => {
  test('题库会直接进入专项视图', async ({ page }) => {
    await page.goto('/')

    await expect(page.locator('.segmented-nav').getByRole('button', { name: '题库', exact: true })).toHaveClass(/active/)
    await expect(page.locator('.special-layout')).toBeVisible()
    await expect(page.locator('.guide-panel')).toBeVisible()
    await expect(page.locator('.content-mode-switch').getByRole('button', { name: '知识点讲解' })).toHaveClass(/active/)
  })

  test('知识点讲解页会突出学习导引并通过末尾按钮切到练题', async ({ page }) => {
    await page.goto('/')

    const guidePanel = page.locator('.guide-panel')
    await expect(guidePanel).toBeVisible()
    await expect(guidePanel).toContainText('讲师导读')
    await expect(guidePanel).toContainText('知识脉络')
    await expect(guidePanel.locator('.guide-empty, .guide-content').first()).toBeVisible()
    await expect(guidePanel).not.toContainText('开始练这一组')
    await expect(guidePanel).not.toContainText('关联题目')
    await expect(guidePanel).not.toContainText('选择题')
    await expect(guidePanel).not.toContainText('主观题')
    await expect(guidePanel).not.toContainText('当前先展示系统导读')

    const ctaButton = guidePanel.getByRole('button', { name: /当前知识点已学完，去刷题测试/ })
    await expect(ctaButton).toBeVisible()
    await ctaButton.click()

    const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.q-grid, .empty-tip').first()).toBeVisible()
  })

  test('整卷模拟提升到顶层入口，游客点击会触发登录', async ({ page }) => {
    await page.goto('/')

    await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
    await expect(page.getByRole('dialog', { name: '登录' })).toBeVisible()
  })
})
