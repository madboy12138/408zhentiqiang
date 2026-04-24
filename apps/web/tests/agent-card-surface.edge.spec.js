import { expect, test } from '@playwright/test'
import {
  closeSurface,
  openSurfaceCard,
  setupAgentCardSurface
} from './agent-card-surface.fixture.js'

test('Agent 卡片 surface mode 在桌面端可切换并取消延迟首句', async ({ page }) => {
  await setupAgentCardSurface(page)
  await page.goto('/agent')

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
  await closeSurface(page)

  await openSurfaceCard(page, '查看解析')
  await expect(page.locator('.card-open-surface')).toHaveAttribute('data-mode', 'modal')
})
