import { expect, test } from '@playwright/test'
import { expireExamSessionInBackend } from './helpers/examSession'
import {
  E2E_EXAM_CODE,
  buildExamApiPath,
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  registerAccount
} from './helpers/userSession'

function delay(ms) {
  return new Promise((resolve) => {
    setTimeout(resolve, ms)
  })
}

async function expectLandingFollowUpState(page, year) {
  await expect(page.getByText('历次模考记录').first()).toBeVisible()
  await expect(
    page.locator('.hero-banner').getByRole('button', { name: /^(进入复盘|查看最新结果)$/ })
  ).toBeVisible()
  await expect(page.locator('.year-nav-item.active')).toContainText(/待复盘|批改中/)
  await expect(page.getByText(new RegExp(`${year} 年还没有形成复盘档案`)).first()).toBeVisible()
}

test.describe.serial('Edge 模拟考试超时体验', () => {
  test('考试到时后会自动保存并交卷', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_timeout_user', '超时员')
    const { year, question } = await getChoiceFixture(request)
    let accessToken = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await page.getByRole('button', { name: '登录', exact: true }).click()
      await registerAccount(page, credentials)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

      await page.clock.install({ time: Date.now() })
      await page.route(/\/api\/v1\/exams\/sessions\/\d+\/submit$/, async (route) => {
        await delay(400)
        await route.continue()
      })

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
      await targetYearNavItem.click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${year} 年模考`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/session/\\d+\\?.*year=${year}.*$`))

      await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
      const optionIndex = Array.isArray(question.options)
        ? Math.max(
            question.options.findIndex((item) => String(item?.key || '').toUpperCase() === String(question.answer || '').toUpperCase()),
            0
          )
        : 0
      await page.locator('.exam-option-btn').nth(optionIndex).click()
      await page.clock.fastForward('00:01')
      await expect(page.locator('.save-status')).toContainText('已自动保存')

      await page.clock.fastForward('03:00:05')
      await expect(page.locator('.exam-auto-submit-tip')).toBeVisible()
      await expect(page.locator('.exam-result-view')).toBeVisible({ timeout: 15_000 })

      const currentSessionPayload = await fetchAuthedJson(
        request,
        accessToken,
        buildExamApiPath('/api/v1/exams/sessions/current')
      )
      expect(currentSessionPayload?.session).toBeFalsy()

      await page.getByRole('button', { name: '返回真题模考首页', exact: true }).click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
      await expectLandingFollowUpState(page, year)
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })

  test('超时结束后的首页会显示 expired 状态而不是继续考试入口', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_expired_user', '过期员')
    const { year, question } = await getChoiceFixture(request)
    let accessToken = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await page.getByRole('button', { name: '登录', exact: true }).click()
      await registerAccount(page, credentials)

      accessToken = await getAccessToken(page)
      expect(accessToken).not.toBe('')

    const createPayload = await fetchAuthedJson(request, accessToken, '/api/v1/exams/sessions', {
      method: 'POST',
      data: JSON.stringify({
        examCode: E2E_EXAM_CODE,
        mode: 'year_full',
        year
      }),
        headers: { 'Content-Type': 'application/json' }
      })
      const sessionId = Number(createPayload?.session?.id || 0)
      expect(sessionId).toBeGreaterThan(0)

      await fetchAuthedJson(
        request,
        accessToken,
        buildExamApiPath(`/api/v1/exams/sessions/${sessionId}/answers/${question.questionUid}`),
        {
        method: 'PUT',
        data: JSON.stringify({
          selectedOption: String(question.answer || '').toUpperCase(),
          subjectiveAnswer: '',
          isMarked: true
        }),
        headers: { 'Content-Type': 'application/json' }
        }
      )

      expireExamSessionInBackend(sessionId, 180)
      const currentSessionPayload = await fetchAuthedJson(
        request,
        accessToken,
        buildExamApiPath('/api/v1/exams/sessions/current')
      )
      expect(currentSessionPayload?.session).toBeFalsy()

      await page.goto(buildExamPath('/mock-exam'))
      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
      await targetYearNavItem.click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))

      await expectLandingFollowUpState(page, year)
      await expect(page.locator('.dashboard-panel')).toContainText('本年均分')
      await expect(page.locator('.dashboard-panel')).toContainText('本年正确率')

      const statsPayload = await fetchAuthedJson(request, accessToken, buildExamApiPath('/api/v1/exams/stats/yearly'))
      expect(Number(statsPayload?.overall?.expiredSessionCount || 0)).toBeGreaterThanOrEqual(1)
      expect(statsPayload?.years?.some((item) => Number(item?.year || 0) === year && item?.latestStatus === 'expired')).toBeTruthy()
    } finally {
      if (accessToken) {
        await deleteAccountByApi(request, accessToken, credentials.password).catch(() => {})
      }
    }
  })
})
