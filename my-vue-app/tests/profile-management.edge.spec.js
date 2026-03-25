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

test.describe.serial('个人资料 Edge 测试', () => {
  test('登录后可以更新昵称，资料弹窗不再展示旧学习摘要', async ({ page, request }) => {
    const credentials = createCredentials('profile_user', '资料测试员')
    const { year, question } = await getChoiceFixture(request)
    const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
    const correctOption = String(question.answer || '').trim()
    const wrongOption = optionKeys.find((key) => key && key !== correctOption) || optionKeys[0]
    const updatedNickname = `${credentials.nickname}-已更新`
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

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await expect(avatarDialog).not.toContainText('学习摘要')
      await expect(avatarDialog).not.toContainText('累计覆盖')
      await expect(avatarDialog).toContainText('模考概览')
      await expect(avatarDialog).not.toContainText('模考整体水平会沉淀在这里')

      const nicknameInput = avatarDialog.getByPlaceholder('请输入昵称')
      await nicknameInput.fill(updatedNickname)
      await avatarDialog.getByRole('button', { name: '保存资料' }).click()

      await expect(avatarDialog.getByText('个人资料已更新')).toBeVisible()
      await expect(page.locator('.user-pill .user-name')).toHaveText(updatedNickname)

      await avatarDialog.locator('button.close-btn').click()
      await expect(avatarDialog).toBeHidden()

      await page.reload()
      await expect(page.locator('.user-pill .user-name')).toHaveText(updatedNickname)

      await page.locator('.user-pill').click()
      const reopenedDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(reopenedDialog).toBeVisible()
      await expect(reopenedDialog.getByPlaceholder('请输入昵称')).toHaveValue(updatedNickname)
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
