import { expect, test } from '@playwright/test'
import {
  closeSurface,
  openSurfaceCard,
  setupAgentCardSurface
} from './agent-card-surface.fixture.js'

test('Agent 卡片 surface mode 在移动端降级 canvas 并保留 immersive', async ({ page }) => {
  await setupAgentCardSurface(page)
  await page.goto('/agent?exam=408')
  await expect(page.locator('.agent-countdown')).toContainText(/D-/)

  await openSurfaceCard(page, '查看详情')
  await expect(page.locator('.card-open-surface')).toHaveAttribute('data-mode', 'modal')
  await closeSurface(page)

  await openSurfaceCard(page, '继续答题')
  await expect(page.locator('.card-open-surface')).toHaveAttribute('data-mode', 'immersive')
})
