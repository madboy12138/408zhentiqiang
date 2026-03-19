import { expect, test } from '@playwright/test'
import {
  closeDrawer,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  getSubjectiveFixture,
  openChoiceQuestion,
  openSubjectiveQuestion,
  registerAccount
} from './helpers/userSession'

function optionButton(page, optionKey) {
  return page
    .locator('.option-btn', {
      has: page.locator('.option-key', { hasText: new RegExp(`^${optionKey}$`) })
    })
    .first()
}

test.describe.serial('错题本累计学习概览 Edge 测试', () => {
  test('登录后错题本中的累计学习概览会和后端统计一起更新', async ({ page, request }) => {
    const credentials = createCredentials('stats_user', '统计测试员')
    const { year: choiceYear, question: choiceQuestion } = await getChoiceFixture(request)
    const { year: subjectiveYear, question: subjectiveQuestion } = await getSubjectiveFixture(request)
    const optionKeys = Array.isArray(choiceQuestion.options)
      ? choiceQuestion.options.map((item) => String(item?.key || '').trim())
      : []
    const correctOption = String(choiceQuestion.answer || '').trim()
    const wrongOption = optionKeys.find((key) => key && key !== correctOption) || optionKeys[0]
    const subjectiveAnswer = `主观题统计回归答案 ${Date.now()}`
    let accessToken = ''

    expect(correctOption).not.toBe('')
    expect(wrongOption).not.toBe('')

    try {
      await openChoiceQuestion(page, choiceYear, choiceQuestion.questionId, choiceQuestion.subject)
      await page.getByRole('button', { name: '立即登录' }).click()
      await registerAccount(page, credentials)

      await closeDrawer(page)
      await openChoiceQuestion(page, choiceYear, choiceQuestion.questionId, choiceQuestion.subject)
      await optionButton(page, wrongOption).click()
      await page.getByRole('button', { name: '提交答案' }).click()
      await expect(page.locator('.collect-star')).toHaveClass(/active/)

      await closeDrawer(page)
      await openSubjectiveQuestion(page, subjectiveYear, subjectiveQuestion.questionId, subjectiveQuestion.subject)
      await page.locator('.essay-input').fill(subjectiveAnswer)
      await page.getByRole('button', { name: '提交作答' }).click()
      await expect(page.locator('.subjective-latest-card')).toContainText(subjectiveAnswer)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await expect
        .poll(async () => {
          const payload = await fetchAuthedJson(request, accessToken, '/api/v1/stats/overview')
          return Number(payload?.overview?.submittedQuestions || 0)
        })
        .toBeGreaterThanOrEqual(2)

      await expect
        .poll(async () => {
          const payload = await fetchAuthedJson(request, accessToken, '/api/v1/stats/overview')
          return Number(payload?.overview?.wrongCollected || 0)
        })
        .toBeGreaterThanOrEqual(1)

      await expect
        .poll(async () => {
          const payload = await fetchAuthedJson(request, accessToken, '/api/v1/stats/overview')
          return Number(payload?.overview?.statuses?.unknown || 0)
        })
        .toBeGreaterThanOrEqual(1)

      await expect
        .poll(async () => {
          const payload = await fetchAuthedJson(request, accessToken, '/api/v1/stats/overview')
          return Number(payload?.overview?.statuses?.fuzzy || 0)
        })
        .toBeGreaterThanOrEqual(1)

      const statsPayload = await fetchAuthedJson(request, accessToken, '/api/v1/stats/overview')
      const wrongCollected = Number(statsPayload?.overview?.wrongCollected || 0)

      await closeDrawer(page)
      await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()

      const statsPanel = page.locator('.learning-stats')
      await expect(statsPanel).toBeVisible()
      await expect(statsPanel).toContainText('累计学习概览')
      await expect(statsPanel).toContainText('错题回刷池')
      await expect(statsPanel).toContainText('掌握状态分布')
      await expect(statsPanel).toContainText('回刷压力最大')
      await expect(statsPanel.locator('.status-segment')).toHaveCount(4)
      await expect(statsPanel.locator('.review-card strong').first()).toHaveText(String(wrongCollected))
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
