import { expect, test } from '@playwright/test'
import {
  closeSurface,
  openSurfaceCard,
  selectTextInside,
  setupAgentCardSurface
} from './agent-card-surface.fixture.js'

test('Agent 卡片 surface mode 在桌面端可切换并取消延迟首句', async ({ page }) => {
  await setupAgentCardSurface(page, { snippetFailOnce: true })
  await page.goto('/agent?exam=408')
  await expect(page.locator('.agent-countdown')).toContainText(/D-/)

  await openSurfaceCard(page, '查看详情')
  await expect(page.locator('.card-open-surface')).toHaveAttribute('data-mode', 'canvas')
  await page.locator('.canvas-composer textarea').fill('先把计划改轻一点')
  await page.locator('.canvas-composer').getByRole('button', { name: '发送' }).click()
  await page.waitForTimeout(2700)
  await expect(page.locator('.canvas-message', { hasText: '先把计划改轻一点' })).toBeVisible()
  await expect(page.locator('.canvas-message', { hasText: '我先等你看完' })).toHaveCount(0)
  await closeSurface(page)

  await openSurfaceCard(page, '继续答题')
  await expect(page.locator('.card-open-surface')).toHaveAttribute('data-mode', 'immersive')
  await selectTextInside(page, '.stem-text')
  await expect(page.getByRole('button', { name: '问 AI 这段' })).toBeVisible()
  await page.getByRole('button', { name: '问 AI 这段' }).click()
  await expect(page.getByText('模拟 snippet 失败')).toBeVisible()
  await page.getByRole('button', { name: '重试' }).click()
  await expect(page.getByText('这段是在解释单链表只能顺序访问。')).toBeVisible()
  await closeSurface(page)

  await openSurfaceCard(page, '查看解析')
  await expect(page.locator('.card-open-surface')).toHaveAttribute('data-mode', 'modal')
  await closeSurface(page)

  await openSurfaceCard(page, '查看讲解')
  await expect(page.locator('.card-open-surface')).toHaveAttribute('data-mode', 'canvas')
  await selectTextInside(page, '.concept-explanation-card .markdown-part')
  await expect(page.getByLabel('批注内容')).toBeVisible()
  await page.getByLabel('批注内容').fill('注意顺序访问代价')
  await page.getByRole('button', { name: '保存批注' }).click()
  await expect(page.locator('mark.user-annotation-highlight')).toBeVisible()
  await expect(page.getByText('注意顺序访问代价')).toBeVisible()
  await page.locator('.append-editor textarea').fill('补充：尾插需要维护 tail 指针。')
  await expect(page.locator('.append-editor textarea')).toHaveValue('补充：尾插需要维护 tail 指针。')
})
