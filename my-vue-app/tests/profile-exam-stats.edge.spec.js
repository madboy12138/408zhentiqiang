import { expect, test } from '@playwright/test'
import { createCredentials, deleteAccountByApi, getAccessToken, registerAccount } from './helpers/userSession'

const EMPTY_EXAM_STATS_PAYLOAD = {
  overall: {
    endedSessionCount: 0,
    submittedSessionCount: 0,
    expiredSessionCount: 0,
    averageObjectiveScore: 0,
    averageObjectiveAccuracy: 0,
    averageDurationMinutes: 0,
    bestObjectiveScore: 0,
    bestObjectiveTotalScore: 0,
    bestYear: 0,
    latestObjectiveScore: 0,
    latestObjectiveTotalScore: 0,
    latestYear: 0,
    latestSubmittedAt: '',
    latestUsedMinutes: 0,
    recentTrendDelta: 0
  },
  years: [],
  trend: []
}

async function openLoginDialog(page) {
  await page.goto('/')
  await page.getByRole('button', { name: '登录' }).click()
  await expect(page.getByRole('dialog', { name: '登录' })).toBeVisible()
}

test.describe.serial('个人资料模考概览 Edge 测试', () => {
  test('个人资料弹窗会展示模考概览的加载态和零场模考状态', async ({ page, request }) => {
    const credentials = createCredentials('profile_stats_user', '资料模考测试员')
    let accessToken = ''
    let statsRequestCount = 0
    let releaseStatsResponse = null

    const statsGate = new Promise((resolve) => {
      releaseStatsResponse = resolve
    })

    await page.route('**/api/v1/exams/stats/yearly', async (route) => {
      statsRequestCount += 1
      await statsGate
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(EMPTY_EXAM_STATS_PAYLOAD)
      })
    })

    try {
      await openLoginDialog(page)
      await registerAccount(page, credentials)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await expect(avatarDialog.getByText('模考概览')).toBeVisible()
      await expect(avatarDialog.getByText('正在汇总你的模考整体表现...')).toBeVisible()
      await expect.poll(() => statsRequestCount).toBeGreaterThan(0)

      releaseStatsResponse()

      await expect(avatarDialog.getByText('正在汇总你的模考整体表现...')).toHaveCount(0)
      await expect(avatarDialog.getByText('最近一次')).toBeVisible()
      await expect(avatarDialog.getByText('全部均分')).toBeVisible()
      await expect(avatarDialog.getByText('平均耗时')).toBeVisible()
      await expect(avatarDialog.getByText('最佳成绩')).toBeVisible()
      await expect(avatarDialog.getByText('还没有完整模考')).toBeVisible()
      await expect(avatarDialog.getByText('完成首场后开始累计')).toBeVisible()
      await expect(avatarDialog.getByText('暂无模考耗时')).toBeVisible()
      await expect(avatarDialog.getByText('完成首场后生成')).toBeVisible()
      await expect(avatarDialog.getByText('模考整体水平会沉淀在这里，首页只保留开始、继续和年份决策。')).toBeVisible()
    } finally {
      releaseStatsResponse?.()
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
