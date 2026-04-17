import { expect, test } from '@playwright/test'
import {
  buildExamApiPath,
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getExamBottomActionBar,
  getExamBottomActionButtons,
  getExamChoiceOptionButton,
  getChoiceFixture,
  getNonDefaultChoiceFixture,
  openLoginDialogFromProtectedGate,
  registerAccount
} from './helpers/userSession'

async function expectLandingFollowUpState(page, year) {
  await expect(page.getByText('记录').first()).toBeVisible()
  await expect(
    page.locator('.hero-banner').getByRole('button', { name: /^(复盘|结果)$/ })
  ).toBeVisible()
  await expect(page.locator('.year-nav-item.active')).toContainText(/待复盘|批改中/)
  await expect(page.getByText(new RegExp(`${year} 年暂无记录`)).first()).toBeVisible()
}

test.describe.serial('Edge 模拟考试', () => {
  test('游客点击模拟考试会进入登录门禁并可打开登录', async ({ page }) => {
    await page.goto(buildExamPath('/mock-exam'))
    await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
    await expect(page).toHaveURL(/\/mock-exam(?:\?.*)?$/)
    await openLoginDialogFromProtectedGate(page)
  })

  test('登录后可以创建、恢复、交卷并查看历史', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_user', '考试员')
    const { year, question } = await getChoiceFixture(request)

    await page.goto(buildExamPath('/mock-exam'))
    await page.getByRole('button', { name: '登录', exact: true }).click()
    await registerAccount(page, credentials)

    await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
    await expect(page.locator('.mock-exam-view')).toBeVisible()
    await expect(page.locator('.global-overview-panel')).toBeVisible()
    await expect(page.locator('.module-head')).toHaveCount(0)
    await expect(page.locator('.hero-panel')).toBeVisible()
    await expect(page.locator('.hero-panel .hero-banner')).toBeVisible()

    const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
    await expect(targetYearNavItem).toBeVisible()
    await targetYearNavItem.click()
    await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))

    await page.locator('.hero-banner').getByRole('button', { name: `开始 ${year} 年`, exact: true }).click()
    await expect(page.locator('.exam-shell')).toBeVisible()
    await expect(page).toHaveURL(new RegExp(`/mock-exam/session/\\d+\\?.*year=${year}.*$`))

    await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
    await getExamChoiceOptionButton(page, question.answer).click()
    await expect(page.locator('.save-status')).toContainText('已自动保存')
    const answeredCard = page.getByRole('button', { name: new RegExp(`第 ${question.questionId} 题.*已作答`) })
    await expect(answeredCard).toBeVisible()
    await expect(answeredCard).toHaveClass(/answered/)
    await expect(page.locator('.answer-card-legend')).toContainText('已作答')

    const token = await getAccessToken(page)
    expect(token).toBeTruthy()

    const currentPayload = await fetchAuthedJson(request, token, buildExamApiPath('/api/v1/exams/sessions/current'))
    const sessionId = Number(currentPayload?.session?.id || 0)
    expect(sessionId).toBeGreaterThan(0)

    const detailPayload = await fetchAuthedJson(request, token, buildExamApiPath(`/api/v1/exams/sessions/${sessionId}`))
    const savedAnswer = Array.isArray(detailPayload?.answers)
      ? detailPayload.answers.find((item) => item.questionUid === question.questionUid)
      : null
    expect(savedAnswer?.selectedOption).toBe(String(question.answer || '').toUpperCase())

    await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
    await expect(page.locator('.mock-exam-view')).toBeVisible()
    await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
    await expect(page.locator('.hero-banner').getByRole('button', { name: '继续本场', exact: true })).toBeVisible()

    await page.locator('.hero-banner').getByRole('button', { name: '继续本场', exact: true }).click()
    await expect(page.locator('.exam-shell')).toBeVisible()
    await expect(page).toHaveURL(new RegExp(`/mock-exam/session/${sessionId}\\?.*year=${year}.*$`))
    await expect(getExamChoiceOptionButton(page, question.answer)).toHaveClass(/active/)

    await page.getByRole('button', { name: '交卷' }).click()
    const submitDialog = page.getByRole('dialog', { name: '确认交卷？' })
    await expect(submitDialog).toBeVisible()
    await expect(page.locator('.exam-submit-mask')).toBeVisible()
    await expect(submitDialog).toContainText('交卷后进入评分流程，主观题答案保留用于复盘。')
    await expect(submitDialog).toContainText('未作答')
    await expect(submitDialog).toContainText('返回检查')

    const submitDialogStyle = await page.locator('.exam-submit-dialog').evaluate((node) => {
      const style = window.getComputedStyle(node)
      return {
        backgroundColor: style.backgroundColor,
        backgroundImage: style.backgroundImage,
        borderRadius: style.borderRadius
      }
    })
    expect(submitDialogStyle.backgroundColor).toBe('rgb(255, 255, 255)')
    expect(submitDialogStyle.backgroundImage).toBe('none')
    expect(submitDialogStyle.borderRadius).toBe('12px')

    const primarySubmitButtonStyle = await submitDialog.getByRole('button', { name: '交卷', exact: true }).evaluate((node) => {
      const style = window.getComputedStyle(node)
      return {
        cardAccent: style.getPropertyValue('--card-accent').trim(),
        illustrationEnd: style.getPropertyValue('--card-illustration-end').trim(),
        backgroundColor: style.backgroundColor,
        backgroundImage: style.backgroundImage,
        color: style.color,
        opacity: style.opacity
      }
    })
    expect(primarySubmitButtonStyle.cardAccent).toBeTruthy()
    expect(primarySubmitButtonStyle.illustrationEnd).toBeTruthy()
    expect(primarySubmitButtonStyle.backgroundImage).not.toBe('none')
    expect(primarySubmitButtonStyle.color).toBe('rgb(255, 255, 255)')
    expect(primarySubmitButtonStyle.opacity).toBe('1')

    await submitDialog.getByRole('button', { name: '交卷', exact: true }).click()

    await expect(page.locator('.exam-result-view')).toBeVisible()
    await expect(page.getByText('模考结果')).toBeVisible()
    await expect(page.getByText(`${year} 年真题模考`).first()).toBeVisible()
    await expect(page).toHaveURL(new RegExp(`/mock-exam/result/${sessionId}\\?.*year=${year}.*$`))

    const resultPayload = await fetchAuthedJson(request, token, buildExamApiPath(`/api/v1/exams/sessions/${sessionId}/result`))
    expect(resultPayload?.session?.status).toBe('submitted')

    await page.locator('.result-head .page-back-btn').click()
    await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
    await expectLandingFollowUpState(page, year)
    await expect(page.locator('.year-nav-item.active .year-nav-state')).toContainText(/待复盘|批改中/)
    await expect(page.locator('.year-nav-item.active .year-nav-score')).toBeVisible()
    await expect(page.locator('.year-nav-item:not(.active) .year-nav-score')).toHaveCount(0)
    await expect(page.locator('.year-nav-orb')).toHaveCount(0)

    const historyPayload = await fetchAuthedJson(request, token, buildExamApiPath('/api/v1/exams/history'))
    expect(Array.isArray(historyPayload?.items)).toBeTruthy()
    expect(historyPayload.items.some((item) => Number(item?.id || 0) === sessionId)).toBeTruthy()

    await deleteAccountByApi(request, token, credentials.password)
  })

  test('选择非默认年份后，从 session 返回 landing 仍停留在该年份', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_non_default_user', '跨年份员')
    const { year } = await getNonDefaultChoiceFixture(request)
    let token = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await page.getByRole('button', { name: '登录', exact: true }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).toBeTruthy()

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
      await targetYearNavItem.click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))

      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${year} 年`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/session/\\d+\\?.*year=${year}.*$`))

      await page.locator('.exam-shell').getByRole('button', { name: '返回模考首页', exact: true }).click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
      await expect(page.locator('.hero-copy h2')).toHaveText(`${year} 年模考`)
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('切换题目后刷新页面，仍保持当前作答题目', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_refresh_user', '刷新恢复员')
    const { year } = await getChoiceFixture(request)
    let token = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await page.getByRole('button', { name: '登录', exact: true }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).toBeTruthy()

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
      await targetYearNavItem.click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))

      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${year} 年`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/session/\\d+\\?.*year=${year}.*$`))

      const firstQuestionOrder = await page.locator('.question-order').textContent()
      await page.getByRole('button', { name: '下一题' }).click()
      await expect(page.locator('.question-order')).not.toHaveText(firstQuestionOrder || '')

      const currentQuestionOrder = await page.locator('.question-order').textContent()
      await expect
        .poll(() => new URL(page.url()).searchParams.get('questionUid') || '')
        .not.toBe('')

      await page.reload()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page.locator('.question-order')).toHaveText(currentQuestionOrder || '')
      await expect
        .poll(() => new URL(page.url()).searchParams.get('questionUid') || '')
        .not.toBe('')
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('选择非默认年份后，从 result 返回 landing 仍停留在该年份', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_non_default_result_user', '跨结果员')
    const { year } = await getNonDefaultChoiceFixture(request)
    let token = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await page.getByRole('button', { name: '登录', exact: true }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).toBeTruthy()

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
      await targetYearNavItem.click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))

      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${year} 年`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()

      await page.getByRole('button', { name: '交卷' }).click()
      await page.getByRole('dialog', { name: '确认交卷？' }).getByRole('button', { name: '交卷', exact: true }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/result/\\d+\\?.*year=${year}.*$`))

      await page.locator('.result-head .page-back-btn').click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
      await expect(page.locator('.hero-copy h2')).toHaveText(`${year} 年模考`)
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('开始另一年时会先提示继续未完成考试，放弃后可重新开始其他年份', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_abandon_user', '放弃员')
    const firstFixture = await getChoiceFixture(request)
    const secondFixture = await getNonDefaultChoiceFixture(request)
    const firstYear = Number(firstFixture.year)
    const secondYear = Number(secondFixture.year)
    let token = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await page.getByRole('button', { name: '登录', exact: true }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).toBeTruthy()

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.locator('.year-nav-item', { hasText: String(firstYear) }).first().click()
      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${firstYear} 年`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/session/\\d+\\?.*year=${firstYear}.*$`))

      await page.getByRole('button', { name: `第 ${firstFixture.question.questionId} 题` }).click()
      await getExamChoiceOptionButton(page, firstFixture.question.answer).click()
      await expect(page.locator('.save-status')).toContainText('已自动保存')

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.locator('.year-nav-item', { hasText: String(secondYear) }).first().click()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${secondYear}.*$`))

      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${secondYear} 年`, exact: true }).click()
      const resumeDialog = page.getByRole('dialog', { name: '继续未完成模考' })
      await expect(resumeDialog).toBeVisible()
      await expect(resumeDialog).toContainText(`${firstYear} 年`)
      await resumeDialog.getByRole('button', { name: '取消', exact: true }).click()
      await expect(resumeDialog).toBeHidden()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${secondYear}.*$`))

      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${secondYear} 年`, exact: true }).click()
      await expect(resumeDialog).toBeVisible()
      await resumeDialog.getByRole('button', { name: '继续本场', exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/session/\\d+\\?.*year=${firstYear}.*$`))

      await page.getByRole('button', { name: '放弃考试', exact: true }).click()
      const abandonDialog = page.getByRole('dialog', { name: '确认放弃考试？' })
      await expect(abandonDialog).toBeVisible()
      await expect(abandonDialog).toContainText('不计入统计')
      await abandonDialog.getByRole('button', { name: '确认放弃', exact: true }).click()

      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${firstYear}.*$`))

      const abandonedItem = page.locator('.timeline-item', { hasText: '已放弃' }).first()
      await expect(abandonedItem).toBeVisible()
      await expect(abandonedItem).toContainText('已答')
      await expect(abandonedItem.getByRole('button', { name: '结果', exact: true })).toHaveCount(0)
      await expect(abandonedItem.getByRole('button', { name: '复盘', exact: true })).toHaveCount(0)

      const statsPayload = await fetchAuthedJson(request, token, buildExamApiPath('/api/v1/exams/stats/yearly'))
      const firstYearStats = Array.isArray(statsPayload?.years)
        ? statsPayload.years.find((item) => Number(item?.year || 0) === firstYear)
        : null
      expect(Number(firstYearStats?.attemptCount || 0)).toBe(0)

      await page.locator('.year-nav-item', { hasText: String(secondYear) }).first().click()
      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${secondYear} 年`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/session/\\d+\\?.*year=${secondYear}.*$`))
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('新版模考页在桌面与窄屏下保持清晰层级', async ({ page, request }) => {
    const credentials = createCredentials('edge_exam_layout_user', '布局员')
    const { year, question } = await getChoiceFixture(request)
    let token = ''

    try {
      await page.goto(buildExamPath('/mock-exam'))
      await page.getByRole('button', { name: '登录', exact: true }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).toBeTruthy()

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      const targetYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
      await targetYearNavItem.click()

      await page.locator('.hero-banner').getByRole('button', { name: `开始 ${year} 年`, exact: true }).click()
      await expect(page.locator('.exam-shell')).toBeVisible()

      const sessionLayout = page.locator('.exam-shell-layout')
      const sessionSidebar = page.locator('.exam-sidebar')
      const sessionQuestionPanel = page.locator('.exam-question-panel')
      const sessionHeader = page.locator('.exam-card-header')
      const sessionHeaderSide = page.locator('.exam-card-header-side')
      const sessionBottomBar = getExamBottomActionBar(page)
      const sessionActionButtons = getExamBottomActionButtons(page)

      await expect(sessionLayout).toBeVisible()
      await expect(sessionSidebar).toBeVisible()
      await expect(sessionQuestionPanel).toBeVisible()
      await expect(sessionHeader).toBeVisible()
      await expect(sessionHeaderSide).toBeVisible()
      await expect(sessionBottomBar).toBeVisible()
      await expect(sessionActionButtons).toHaveCount(3)
      await expect(sessionHeader).not.toContainText('本场作答时长')
      await expect(sessionHeader).not.toContainText('标准时长')
      await expect(sessionHeader).not.toContainText('上一轮表现偏弱')
      await expect(sessionHeader).not.toContainText('小幅放宽时间')

      const desktopSidebarBox = await sessionSidebar.boundingBox()
      const desktopQuestionBox = await sessionQuestionPanel.boundingBox()
      const desktopHeaderBox = await sessionHeader.boundingBox()
      const desktopHeaderSideBox = await sessionHeaderSide.boundingBox()
      const desktopBottomBarBox = await sessionBottomBar.boundingBox()

      expect(desktopSidebarBox).toBeTruthy()
      expect(desktopQuestionBox).toBeTruthy()
      expect(desktopHeaderBox).toBeTruthy()
      expect(desktopHeaderSideBox).toBeTruthy()
      expect(desktopBottomBarBox).toBeTruthy()
      expect(desktopSidebarBox.x + desktopSidebarBox.width).toBeLessThan(desktopQuestionBox.x + 8)
      expect(desktopHeaderSideBox.x + desktopHeaderSideBox.width).toBeGreaterThan(desktopHeaderBox.x + desktopHeaderBox.width - 40)
      expect(desktopHeaderSideBox.y).toBeLessThan(desktopHeaderBox.y + 32)
      expect(desktopBottomBarBox.y).toBeGreaterThan(desktopQuestionBox.y + (desktopQuestionBox.height * 0.6))

      await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
      await getExamChoiceOptionButton(page, question.options?.[0]?.key || question.answer).click()
      await expect(page.locator('.save-status')).toContainText('已自动保存')

      await page.setViewportSize({ width: 390, height: 844 })
      await page.reload()
      await expect(page.locator('.exam-shell')).toBeVisible()
      await expect(sessionLayout).toBeVisible()
      await expect(sessionSidebar).toBeVisible()
      await expect(sessionQuestionPanel).toBeVisible()
      await expect(sessionHeaderSide).toBeVisible()
      await expect(sessionBottomBar).toBeVisible()
      await expect(sessionHeaderSide.getByRole('button', { name: '放弃考试', exact: true })).toBeVisible()
      await expect(sessionHeaderSide.getByRole('button', { name: '交卷', exact: true })).toBeVisible()

      const mobileSidebarBox = await sessionSidebar.boundingBox()
      const mobileQuestionBox = await sessionQuestionPanel.boundingBox()
      const mobileBottomBarBox = await sessionBottomBar.boundingBox()
      const mobileButtonMetrics = await sessionActionButtons.evaluateAll((nodes) =>
        nodes.map((node) => ({
          width: node.getBoundingClientRect().width,
          top: node.getBoundingClientRect().top
        }))
      )

      expect(mobileSidebarBox).toBeTruthy()
      expect(mobileQuestionBox).toBeTruthy()
      expect(mobileBottomBarBox).toBeTruthy()
      expect(mobileSidebarBox.y).toBeGreaterThan(mobileQuestionBox.y + mobileQuestionBox.height - 16)
      expect(mobileBottomBarBox.y).toBeGreaterThan(mobileQuestionBox.y + (mobileQuestionBox.height * 0.55))
      expect(mobileButtonMetrics.length).toBe(3)
      expect(mobileButtonMetrics.every((item) => item.width > 44)).toBeTruthy()
      expect(new Set(mobileButtonMetrics.map((item) => Math.round(item.top))).size).toBeGreaterThan(1)

      await page.setViewportSize({ width: 1440, height: 1000 })
      await page.reload()
      await expect(page.locator('.exam-shell')).toBeVisible()

      await page.getByRole('button', { name: '交卷' }).click()
      await page.getByRole('dialog', { name: '确认交卷？' }).getByRole('button', { name: '交卷', exact: true }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()

      await page.getByRole('button', { name: '查看全卷解析', exact: true }).click()
      await expect(page.locator('.exam-review-view')).toBeVisible()

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await expect(targetYearNavItem).toBeVisible()
      await expect(targetYearNavItem.locator('.year-nav-state')).toContainText(/未开始|\d+ 场|待复盘|批改中/)
      await expect(targetYearNavItem.locator('.year-nav-orb')).toHaveCount(0)

      const heroPanel = page.locator('.hero-panel')
      const firstFooterStat = page.locator('.dashboard-panel .hero-footer-stat').first()
      const recordsPanel = page.locator('.records-panel')

      await expect(heroPanel).toBeVisible()
      await expect(firstFooterStat).toBeVisible()
      await expect(targetYearNavItem).toBeVisible()
      await expect(recordsPanel).toBeVisible()

      const desktopYearBox = await targetYearNavItem.boundingBox()
      const desktopHeroBox = await heroPanel.boundingBox()
      const desktopStatBox = await firstFooterStat.boundingBox()
      const desktopRecordBox = await recordsPanel.boundingBox()

      expect(desktopYearBox).toBeTruthy()
      expect(desktopHeroBox).toBeTruthy()
      expect(desktopStatBox).toBeTruthy()
      expect(desktopRecordBox).toBeTruthy()
      expect(desktopYearBox.y + desktopYearBox.height).toBeLessThan(desktopHeroBox.y + 24)
      expect(desktopHeroBox.y).toBeGreaterThan(desktopYearBox.y + desktopYearBox.height - 24)
      expect(desktopStatBox.y).toBeGreaterThan(desktopHeroBox.y + (desktopHeroBox.height * 0.45))
      expect(desktopRecordBox.y).toBeGreaterThan(desktopHeroBox.y + desktopHeroBox.height - 24)

      await page.setViewportSize({ width: 390, height: 844 })
      await page.reload()

      const mobileYearNavItem = page.locator('.year-nav-item', { hasText: String(year) }).first()
      const mobileHeroPanel = page.locator('.hero-panel')
      const mobileFirstFooterStat = page.locator('.dashboard-panel .hero-footer-stat').first()
      const mobileRecordsPanel = page.locator('.records-panel')
      const mobileYearScroll = page.locator('.year-nav-scroll')

      await expect(mobileYearNavItem).toBeVisible()
      await expect(mobileYearNavItem.locator('.year-nav-state')).toContainText(/未开始|\d+ 场|待复盘|批改中/)
      await expect(mobileYearNavItem.locator('.year-nav-orb')).toHaveCount(0)
      await expect(mobileHeroPanel).toBeVisible()
      await expect(mobileFirstFooterStat).toBeVisible()
      await expect(mobileRecordsPanel).toBeVisible()

      const mobileYearBox = await mobileYearNavItem.boundingBox()
      const mobileHeroBox = await mobileHeroPanel.boundingBox()
      const mobileStatBox = await mobileFirstFooterStat.boundingBox()
      const mobileRecordBox = await mobileRecordsPanel.boundingBox()
      const yearScrollMetrics = await mobileYearScroll.evaluate((node) => ({
        clientWidth: node.clientWidth,
        scrollWidth: node.scrollWidth
      }))

      expect(mobileYearBox).toBeTruthy()
      expect(mobileHeroBox).toBeTruthy()
      expect(mobileStatBox).toBeTruthy()
      expect(mobileRecordBox).toBeTruthy()
      expect(yearScrollMetrics.scrollWidth).toBeGreaterThan(yearScrollMetrics.clientWidth)
      expect(mobileHeroBox.y).toBeGreaterThan(mobileYearBox.y + mobileYearBox.height - 16)
      expect(mobileStatBox.y).toBeGreaterThan(mobileHeroBox.y + (mobileHeroBox.height * 0.45))
      expect(mobileRecordBox.y).toBeGreaterThan(mobileHeroBox.y + mobileHeroBox.height - 16)
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
