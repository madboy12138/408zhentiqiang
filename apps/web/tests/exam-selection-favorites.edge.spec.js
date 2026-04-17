import { expect, test } from '@playwright/test'
import { createCredentials, deleteAccountByApi, getAccessToken, registerAccount } from './helpers/userSession'

async function openLoginDialog(page) {
  await page.getByRole('button', { name: '登录', exact: true }).click()

  const loginDialog = page.getByRole('dialog', { name: '登录' })
  await expect(loginDialog).toBeVisible()
  return loginDialog
}

test.describe.serial('选科收藏链路 Edge', () => {
  test('登录后收藏、刷新后默认进入我的科目、取消收藏后状态立即更新', async ({ page, request }) => {
    const credentials = createCredentials('exam_select_favorite_user', '收藏测试员')
    let token = ''

    try {
      await page.goto('/exam-select')
      await openLoginDialog(page)
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')

      await expect(page.locator('.category-tab.is-active')).toHaveText('专业课')
      await expect(page.locator('.exam-card')).toHaveCount(4)

      const targetCard = page.locator('.exam-card').filter({ hasText: '408 计科' })
      await expect(targetCard).toHaveCount(1)
      await targetCard.getByRole('button', { name: '收藏到我的科目', exact: true }).click()

      await expect(targetCard.getByRole('button', { name: '已收藏', exact: true })).toBeVisible()
      await expect(targetCard.getByRole('button', { name: '已收藏', exact: true })).toHaveAttribute('aria-pressed', 'true')

      await page.reload()

      await expect(page.locator('.category-tab.is-active')).toHaveText('我的科目')
      await expect(page.locator('.exam-panel .exam-card')).toHaveCount(1)
      await expect(page.locator('.exam-panel .exam-card')).toContainText('408 计科')
      await expect(page.locator('.exam-panel .favorite-toggle')).toContainText('取消收藏')

      const favoriteCard = page.locator('.exam-panel .exam-card')
      await favoriteCard.getByRole('button', { name: '取消收藏', exact: true }).click()

      await expect(page.locator('.exam-panel .exam-card')).toHaveCount(0)
      await expect(page.locator('.welcome-empty')).toContainText('暂无常用科目')
      await expect(page.locator('.category-tab.is-active')).toHaveText('我的科目')
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
