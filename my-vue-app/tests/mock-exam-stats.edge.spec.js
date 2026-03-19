import { expect, test } from '@playwright/test'
import {
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  registerAccount
} from './helpers/userSession'

test.describe.serial('Edge 模拟考试统计', () => {
  test('完成模拟考试后会展示总平均分和年份成绩墙', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_stats_user', '统计员')
    const { year, question } = await getChoiceFixture(request)

    await page.goto('/')
    await page.getByRole('button', { name: '登录' }).click()
    await registerAccount(page, credentials)

    await page.locator('.segmented-nav').getByRole('button', { name: '整卷模拟', exact: true }).click()
    await expect(page.locator('.mock-exam-view')).toBeVisible()
    await expect(page.getByText('推荐行动').first()).toBeVisible()
    await expect(page.getByRole('button', { name: '年份表现' })).toBeVisible()
    await page.getByRole('button', { name: '年份表现' }).click()
    await expect(page.getByText('年份成绩墙').first()).toBeVisible()
    await expect(page.getByText('重点年份').first()).toBeVisible()

    const yearCardBefore = page.locator('.year-card', { hasText: String(year) }).first()
    await expect(yearCardBefore).toContainText('未开始')

    await page.locator('.year-chip', { hasText: String(year) }).first().click()
    await page.getByRole('button', { name: `开始 ${year} 年模拟`, exact: true }).click()
    await expect(page.locator('.exam-shell')).toBeVisible()

    await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
    const optionIndex = Array.isArray(question.options)
      ? Math.max(
          question.options.findIndex((item) => String(item?.key || '').toUpperCase() === String(question.answer || '').toUpperCase()),
          0
        )
      : 0
    await page.locator('.exam-option-btn').nth(optionIndex).click()
    await expect(page.locator('.meta-chip.save')).toContainText('已自动保存')

    await page.getByRole('button', { name: '交卷' }).click()
    await page.getByRole('button', { name: '确认交卷' }).click()
    await expect(page.locator('.exam-result-view')).toBeVisible()
    await page.locator('.result-actions').getByRole('button', { name: '返回模拟考试首页' }).click()

    await expect(page.getByText('整体水平已经挪到个人资料里的模考概览').first()).toBeVisible()
    await page.getByRole('button', { name: '年份表现' }).click()
    const yearCardAfter = page.locator('.year-card', { hasText: String(year) }).first()
    await expect(yearCardAfter).toContainText('首轮')
    await expect(yearCardAfter).toContainText('平均')
    await expect(yearCardAfter).toContainText('最高')
    await expect(yearCardAfter).not.toContainText('未开始')
    await page.getByRole('button', { name: '历史记录' }).click()
    await expect(page.locator('.history-item').first()).toContainText(String(year))

    await page.locator('.user-pill').click()
    const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
    await expect(avatarDialog).toBeVisible()
    await expect(avatarDialog.getByText('模考概览')).toBeVisible()
    await expect(avatarDialog.getByText('最近一次')).toBeVisible()
    await expect(avatarDialog.getByText('全部均分')).toBeVisible()
    await expect(avatarDialog.getByText('最佳成绩')).toBeVisible()
    await avatarDialog.getByRole('button', { name: '关闭' }).click()
    await expect(avatarDialog).toBeHidden()

    const token = await getAccessToken(page)
    expect(token).toBeTruthy()

    const statsPayload = await fetchAuthedJson(request, token, '/api/v1/exams/stats/yearly')
    expect(statsPayload?.overall?.endedSessionCount).toBeGreaterThanOrEqual(1)
    expect(Array.isArray(statsPayload?.years)).toBeTruthy()
    expect(statsPayload.years.some((item) => Number(item?.year || 0) === year)).toBeTruthy()

    await deleteAccountByApi(request, token, credentials.password)
  })
})
