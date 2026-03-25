import { expect, test } from '@playwright/test'
import {
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  openChoiceQuestion,
  registerAccount
} from './helpers/userSession'

async function openDiscussionTab(page, request, credentials) {
  const { year, question } = await getChoiceFixture(request)

  await openChoiceQuestion(page, year, question.questionId, question.subject)
  await page.getByRole('button', { name: '立即登录' }).click()
  await registerAccount(page, credentials)

  await page.locator('.drawer .close-btn').last().click()
  await expect(page.locator('.drawer.open')).toBeHidden()

  await openChoiceQuestion(page, year, question.questionId, question.subject)
  await page.locator('.option-grid .option-btn').first().click()
  await page.getByRole('button', { name: '提交答案' }).click()
  await page.getByRole('tab', { name: '讨论' }).click()
  await expect(page.locator('.comments-card')).toBeVisible()

  return question
}

test.describe.serial('评论过滤 Edge 测试', () => {
  test('广告评论会被拦截，重复评论会提示并保留输入框内容', async ({ page, request }) => {
    const credentials = createCredentials('edge_comment_moderation', '评论过滤员')
    let accessToken = ''

    try {
      const question = await openDiscussionTab(page, request, credentials)
      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      const footerInput = page.locator('.comment-footer .footer-input')
      await expect(page.locator('.comment-helper')).toContainText('请围绕题目讨论')

      const adText = '不会的加 vx 123456，我可以包过'
      await footerInput.fill(adText)
      await page.getByRole('button', { name: '发送' }).click()
      await expect(page.locator('.toast')).toContainText('评论内容可能包含广告或引流信息')
      await expect(footerInput).toHaveValue(adText)

      const commentsPayloadBefore = await fetchAuthedJson(
        request,
        accessToken,
        `/api/v1/comments?question_uid=${encodeURIComponent(question.questionUid)}`
      )
      const commentsBefore = Array.isArray(commentsPayloadBefore?.items) ? commentsPayloadBefore.items : []
      expect(commentsBefore.some((item) => item.content === adText)).toBeFalsy()

      const validText = `这题先看边界条件 ${Date.now()}`
      await footerInput.fill(validText)
      await page.getByRole('button', { name: '发送' }).click()
      await expect(page.locator('.toast')).toContainText('评论已发布')
      await expect(footerInput).toHaveValue('')

      await footerInput.fill(validText)
      await page.getByRole('button', { name: '发送' }).click()
      await expect(page.locator('.toast')).toContainText('评论内容重复度过高，请补充有效信息后再发送')
      await expect(footerInput).toHaveValue(validText)
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
