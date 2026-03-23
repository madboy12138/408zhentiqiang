import { expect, test } from '@playwright/test'
import {
  closeDrawer,
  createCredentials,
  deleteAccountByApi,
  getAccessToken,
  getChoiceFixture,
  openChoiceQuestion,
  registerAccount
} from './helpers/userSession'

function optionButton(page, optionKey) {
  return page
    .locator('.option-btn', {
      has: page.locator('.option-key', { hasText: new RegExp(`^${optionKey}$`) })
    })
    .first()
}

test.describe.serial('错题本与资料面板精简 Edge 测试', () => {
  test('错题本页和个人资料弹窗都不再展示旧学习统计面板', async ({ page, request }) => {
    const credentials = createCredentials('stats_removed_user', '精简测试员')
    const { year, question } = await getChoiceFixture(request)
    const optionKeys = Array.isArray(question.options)
      ? question.options.map((item) => String(item?.key || '').trim())
      : []
    const correctOption = String(question.answer || '').trim()
    const wrongOption = optionKeys.find((key) => key && key !== correctOption) || optionKeys[0]
    let accessToken = ''

    expect(correctOption).not.toBe('')
    expect(wrongOption).not.toBe('')

    try {
      await openChoiceQuestion(page, year, question.questionId, question.subject)
      await page.getByRole('button', { name: '立即登录' }).click()
      await registerAccount(page, credentials)

      await closeDrawer(page)
      await openChoiceQuestion(page, year, question.questionId, question.subject)
      await optionButton(page, wrongOption).click()
      await page.getByRole('button', { name: '提交答案' }).click()
      await closeDrawer(page)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
      await expect(page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)
      await expect(page.locator('.learning-stats')).toHaveCount(0)
      await expect(page.locator('body')).not.toContainText('累计学习概览')

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await expect(avatarDialog).not.toContainText('学习摘要')
      await expect(avatarDialog).not.toContainText('当前短板')
      await expect(avatarDialog).toContainText('模考概览')
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
