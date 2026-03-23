import { expect, test } from '@playwright/test'
import {
  closeDrawer,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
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

test.describe.serial('错题自动收录 Edge 测试', () => {
  test('登录后做错的选择题会自动收录到错题本并在刷新后保留', async ({ page, request }) => {
    const credentials = createCredentials('wrong_auto_user', '自动收录测试员')
    const { year, question } = await getChoiceFixture(request)
    const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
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

      await expect(page.locator('.collect-star')).toHaveClass(/active/)
      await expect(page.locator('.collect-star')).toHaveText('移出错题本')
      await expect(page.locator('.status-badge')).toHaveText('已做做错')
      await expect(page.locator('.feedback-title')).toContainText('回答错误')

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await expect
        .poll(async () => {
          const payload = await fetchAuthedJson(request, accessToken, '/api/v1/wrong-book')
          const items = Array.isArray(payload?.items) ? payload.items : []
          return items.some((item) => item.questionUid === question.questionUid)
        })
        .toBeTruthy()

      await closeDrawer(page)
      await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
      await expect(page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)

      await page.reload()
      await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
      await expect(page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
