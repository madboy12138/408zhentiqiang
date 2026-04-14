import { expect, test } from '@playwright/test'
import {
  E2E_EXAM_CODE,
  buildExamApiPath,
  buildExamPath,
  closeDrawer,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  getAccessToken,
  getChoiceFixture,
  getNonDefaultChoiceFixture,
  expectProtectedLoginGate,
  openLoginDialogFromProtectedGate,
  registerAccount,
  registerAccountByApi,
  writeAuthSessionToPage
} from './helpers/userSession'

const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

test.describe.serial('路由化学习端 Edge 测试', () => {
  async function expectPracticeContext(page) {
    await expect(page).toHaveURL(/\/practice/)
    await expect.poll(() => {
      const params = new URL(page.url()).searchParams
      return [
        params.get('section') || params.get('subject') || '',
        params.get('chapter') || '',
        params.get('point') || '',
        params.get('mode') || ''
      ].join('|')
    }).toBe('cn|cn-chapter-3|CN-3-2|practice')

    await expect(page.locator('.subject-switcher .subject-chip').filter({ hasText: '计算机网络' })).toHaveClass(/active/)
    await expect(page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })).toHaveClass(/active/)
    const selectedPoint = page
      .locator('.chapter-node')
      .filter({ hasText: '第3章 数据链路层' })
      .first()
      .locator('.point-item')
      .filter({ hasText: 'CN-3-2' })
      .first()

    await expect(selectedPoint).toBeVisible()
    await expect(selectedPoint).toHaveClass(/active/)
  }

  test('未登录访问受限路由会保留目标页并通过门禁登录', async ({ page, request }) => {
    const credentials = createCredentials('route_guard_user', '路由守卫员')
    let token = ''

    try {
      await page.goto(buildExamPath('/wrong-book/review'))
      await expect(page).toHaveURL(/\/wrong-book\/review(?:\?.*)?$/)
      await openLoginDialogFromProtectedGate(page)

      await registerAccount(page, credentials)
      await expect(page).toHaveURL(/\/wrong-book\/review(?:\?.*)?$/)
      await expect(page.locator('.wrong-book-review-view')).toBeVisible()

      token = await getAccessToken(page)
      expect(token).not.toBe('')
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('专项训练筛选在工作区切换和浏览器后退中保持路由化', async ({ page, request }) => {
    const credentials = createCredentials('route_practice_restore_user', '专项返回员')
    let token = ''

    try {
      const authPayload = await registerAccountByApi(request, credentials)
      token = authPayload.accessToken
      expect(token).not.toBe('')

      await writeAuthSessionToPage(page, authPayload)
      await page.goto(buildExamPath('/practice'))
      await expect(page.locator('.special-layout')).toBeVisible()

      await page.locator('.subject-switcher .subject-chip').filter({ hasText: '计算机网络' }).click()
      const chapterNode = page.locator('.chapter-node').filter({ hasText: '第3章 数据链路层' }).first()
      await chapterNode.locator('.chapter-main').click()
      await chapterNode.locator('.point-item').filter({ hasText: 'CN-3-2' }).first().click()
      await page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' }).click()
      await expectPracticeContext(page)

      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await expect(page).toHaveURL(/\/mock-exam(?:\?.*)?$/)

      await page.locator('.segmented-nav').getByRole('button', { name: '专项训练', exact: true }).click()
      await expectPracticeContext(page)

      await page.goBack()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await expect(page).toHaveURL(/\/mock-exam(?:\?.*)?$/)

      await page.goBack()
      await expectPracticeContext(page)
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('专项训练矩阵作答颜色在切换模考后保持', async ({ page, request }) => {
    const credentials = createCredentials('route_practice_status_user', '矩阵保色员')
    let token = ''

    try {
      const authPayload = await registerAccountByApi(request, credentials)
      token = authPayload.accessToken
      expect(token).not.toBe('')

      const { year, question } = await getNonDefaultChoiceFixture(request)
      const questionId = Number(question?.questionId || question?.id || 0)
      const answerKey = String(question?.answer || '').trim()
      const answerIndex = (question?.options || []).findIndex((option) => String(option?.key || '').trim() === answerKey)
      expect(questionId).toBeGreaterThan(0)
      expect(answerKey).not.toBe('')
      expect(answerIndex).toBeGreaterThanOrEqual(0)

      await writeAuthSessionToPage(page, authPayload)
      await page.goto(buildExamPath('/practice'))
      await expect(page.locator('.special-layout')).toBeVisible()

      const subjectLabel = SUBJECT_LABEL_MAP[question?.subject]
      if (subjectLabel) {
        await page.locator('.subject-switcher .subject-chip').filter({ hasText: subjectLabel }).first().click()
      }

      const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
      await practiceButton.click()
      await expect(practiceButton).toHaveClass(/active/)

      const questionCell = page.locator('.q-cell').filter({ hasText: new RegExp(`^${String(year).slice(-2)}\\s*${questionId}$`) }).first()
      await questionCell.waitFor()
      await questionCell.click()
      await expect(page.locator('.drawer.open')).toBeVisible()

      await page.locator('.option-grid .option-btn').nth(answerIndex).click()
      await expect(page.getByRole('button', { name: '提交答案' })).toBeEnabled()

      const submitResponse = page.waitForResponse((response) =>
        response.url().includes('/api/v1/answers/submit') && response.request().method() === 'POST'
      )
      await page.getByRole('button', { name: '提交答案' }).click()
      await submitResponse
      await expect(questionCell).toHaveClass(/tone-correct/)

      await closeDrawer(page)
      await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      await page.locator('.segmented-nav').getByRole('button', { name: '专项训练', exact: true }).click()
      await expect(page.locator('.special-layout')).toBeVisible()
      await expect(page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })).toHaveClass(/active/)
      await expect(
        page.locator('.q-cell').filter({ hasText: new RegExp(`^${String(year).slice(-2)}\\s*${questionId}$`) }).first()
      ).toHaveClass(/tone-correct/)
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('模考子流程支持地址直达和前进后退', async ({ page, request }) => {
    const credentials = createCredentials('route_exam_user', '路由模考员')
    let token = ''

    try {
      const { year } = await getChoiceFixture(request)

      await page.goto(buildExamPath('/practice'))
      await page.getByRole('button', { name: '登录' }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')

      const createPayload = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
        method: 'POST',
        data: JSON.stringify({
          examCode: E2E_EXAM_CODE,
          mode: 'year_full',
          year
        }),
        headers: {
          'Content-Type': 'application/json'
        }
      })
      const sessionId = Number(createPayload?.session?.id || 0)
      expect(sessionId).toBeGreaterThan(0)

      await page.goto(buildExamPath(`/mock-exam/session/${sessionId}`))
      await expect(page.locator('.exam-shell')).toBeVisible()

      await fetchAuthedJson(request, token, buildExamApiPath(`/api/v1/exams/sessions/${sessionId}/submit`), {
        method: 'POST',
        data: JSON.stringify({}),
        headers: {
          'Content-Type': 'application/json'
        }
      })

      await page.goto(buildExamPath(`/mock-exam/result/${sessionId}?year=${year}`))
      await expect(page.locator('.exam-result-view')).toBeVisible()
      await expect(page.getByText('真题模考结果')).toBeVisible()

      await page.goto(buildExamPath(`/mock-exam/review/${sessionId}?scope=all&from=result&year=${year}`))
      await expect(page.locator('.exam-review-view')).toBeVisible()

      await page.goBack()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/result/${sessionId}\\?.*year=${year}.*$`))
      await expect(page.locator('.exam-result-view')).toBeVisible()

      await page.goForward()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/review/${sessionId}\\?.*scope=all.*from=result.*year=${year}.*$`))
      await expect(page.locator('.exam-review-view')).toBeVisible()
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('模考正常链路里的页面返回与浏览器后退保持一致', async ({ page, request }) => {
    const credentials = createCredentials('route_exam_back_user', '路由返回员')
    let token = ''

    try {
      const { year } = await getChoiceFixture(request)
      const authPayload = await registerAccountByApi(request, credentials)
      token = authPayload.accessToken
      expect(token).not.toBe('')

      await writeAuthSessionToPage(page, authPayload)
      await page.goto(buildExamPath(`/mock-exam?year=${year}`))
      await expect(page.locator('.mock-exam-view')).toBeVisible()

      const startButton = page.locator('.hero-panel').getByRole('button', { name: `开始 ${year} 年模考`, exact: true })
      await startButton.click()
      await expect(page.locator('.exam-shell')).toBeVisible()

      await page.getByRole('button', { name: '交卷' }).click()
      await page.getByRole('button', { name: '确认交卷' }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()

      const resultUrl = new RegExp(`/mock-exam/result/\\d+\\?.*year=${year}.*$`)
      const reviewUrl = new RegExp(`/mock-exam/review/\\d+\\?.*scope=all.*from=result.*year=${year}.*$`)

      await expect(page).toHaveURL(resultUrl)
      await page.getByRole('button', { name: '查看全卷解析' }).click()
      await expect(page.locator('.exam-review-view')).toBeVisible()
      await expect(page).toHaveURL(reviewUrl)

      await page.getByRole('button', { name: '返回考试结果' }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()
      await expect(page).toHaveURL(resultUrl)

      await page.goBack()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))

      await page.goForward()
      await expect(page.locator('.exam-result-view')).toBeVisible()
      await expect(page).toHaveURL(resultUrl)

      await page.goForward()
      await expect(page.locator('.exam-review-view')).toBeVisible()
      await expect(page).toHaveURL(reviewUrl)
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('直达模考子页时页面返回会 replace 到 fallback 页面', async ({ page, request }) => {
    const credentials = createCredentials('route_exam_direct_user', '路由直达员')
    let token = ''

    try {
      const { year } = await getChoiceFixture(request)
      const authPayload = await registerAccountByApi(request, credentials)
      token = authPayload.accessToken
      expect(token).not.toBe('')

      await writeAuthSessionToPage(page, authPayload)

      const createPayload = await fetchAuthedJson(request, token, '/api/v1/exams/sessions', {
        method: 'POST',
        data: JSON.stringify({
          examCode: E2E_EXAM_CODE,
          mode: 'year_full',
          year
        }),
        headers: {
          'Content-Type': 'application/json'
        }
      })
      const sessionId = Number(createPayload?.session?.id || 0)
      expect(sessionId).toBeGreaterThan(0)

      await fetchAuthedJson(request, token, buildExamApiPath(`/api/v1/exams/sessions/${sessionId}/submit`), {
        method: 'POST',
        data: JSON.stringify({}),
        headers: {
          'Content-Type': 'application/json'
        }
      })

      await page.goto(buildExamPath(`/mock-exam/result/${sessionId}?year=${year}`))
      await expect(page.locator('.exam-result-view')).toBeVisible()
      await page.getByRole('button', { name: '返回真题模考首页', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
      await page.goBack()
      await expect(page).toHaveURL(/\/practice(?:\?.*)?$/)

      await page.goto(buildExamPath(`/mock-exam/review/${sessionId}?scope=all&from=result&year=${year}`))
      await expect(page.locator('.exam-review-view')).toBeVisible()
      await page.getByRole('button', { name: '返回考试结果' }).click()
      await expect(page.locator('.exam-result-view')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam/result/${sessionId}\\?.*year=${year}.*$`))
      await page.goBack()
      await expect(page).toHaveURL(/\/practice(?:\?.*)?$/)

      await page.goto(buildExamPath(`/mock-exam/review/${sessionId}?scope=all&from=landing&year=${year}`))
      await expect(page.locator('.exam-review-view')).toBeVisible()
      await page.getByRole('button', { name: '返回真题模考首页', exact: true }).click()
      await expect(page.locator('.mock-exam-view')).toBeVisible()
      await expect(page).toHaveURL(new RegExp(`/mock-exam\\?.*year=${year}.*$`))
      await page.goBack()
      await expect(page).toHaveURL(/\/practice(?:\?.*)?$/)
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })

  test('受保护路由上的删号会保留目标页并展示登录门禁', async ({ page, request }) => {
    const credentials = createCredentials('route_delete_user', '删号收口员')
    let token = ''

    try {
      await page.goto(buildExamPath('/practice'))
      await page.getByRole('button', { name: '登录' }).click()
      await registerAccount(page, credentials)

      token = await getAccessToken(page)
      expect(token).not.toBe('')

      await page.goto(buildExamPath('/wrong-book'))
      await expect(page.locator('.wrong-book-page')).toBeVisible()

      await page.locator('.user-pill').click()
      const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
      await expect(avatarDialog).toBeVisible()
      await avatarDialog.getByRole('button', { name: '注销账号' }).click()
      await avatarDialog.getByPlaceholder('请输入登录密码').fill(credentials.password)
      await avatarDialog.getByRole('button', { name: '确认注销账号' }).click()

      await expect(page).toHaveURL(/\/wrong-book(?:\?.*)?$/)
      await expectProtectedLoginGate(page)
      await expect(page.getByRole('button', { name: '登录', exact: true })).toBeVisible()
    } finally {
      if (token) {
        await deleteAccountByApi(request, token, credentials.password).catch(() => {})
      }
    }
  })
})
