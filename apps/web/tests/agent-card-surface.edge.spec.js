import { expect, test } from '@playwright/test'
import {
  closeSurface,
  openSurfaceCard,
  setupAgentCardSurface
} from './agent-card-surface.fixture.js'

test('Agent 卡片在桌面端可打开 workspace 并切换卡片详情', async ({ page }) => {
  await setupAgentCardSurface(page, { snippetFailOnce: true })
  await page.goto('/agent?exam=408')
  await expect(page.locator('.agent-countdown')).toContainText(/D-/)

  await openSurfaceCard(page, '查看详情')
  await expect(page.locator('.card-workspace-panel')).toContainText('学习计划')
  await expect(page.getByPlaceholder('继续问「学习计划」...')).toBeVisible()
  await closeSurface(page)

  await openSurfaceCard(page, '继续答题')
  await expect(page.locator('.card-workspace-panel')).toContainText('以下哪项是单链表的特点？')
  await expect(page.getByPlaceholder('继续问「单链表」...')).toBeVisible()
  await closeSurface(page)

  await openSurfaceCard(page, '查看解析')
  await expect(page.locator('.card-workspace-panel')).toContainText('单链表只能顺序访问。')
  await closeSurface(page)

  await openSurfaceCard(page, '查看讲解')
  await expect(page.locator('.card-workspace-panel')).toContainText('单链表通过指针连接结点')
  await expect(page.getByPlaceholder('继续问「单链表」...')).toBeVisible()
})
