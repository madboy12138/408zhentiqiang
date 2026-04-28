import { expect, test } from '@playwright/test'
import {
  closeSurface,
  openSurfaceCard,
  setupAgentCardSurface
} from './agent-card-surface.fixture.js'

test('Agent 卡片在移动端可打开 workspace 并切换卡片详情', async ({ page }) => {
  await setupAgentCardSurface(page)
  await page.goto('/agent?exam=408')
  await expect(page.locator('.agent-countdown')).toContainText(/D-/)

  await openSurfaceCard(page, '查看详情')
  await expect(page.locator('.card-workspace-panel')).toContainText('学习计划')
  await closeSurface(page)

  await openSurfaceCard(page, '继续答题')
  await expect(page.locator('.card-workspace-panel')).toContainText('以下哪项是单链表的特点？')
})
