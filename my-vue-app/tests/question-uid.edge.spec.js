import { expect, test } from '@playwright/test'

const BACKEND_BASE_URL = 'http://127.0.0.1:8000'
const seed = Date.now()
const account = `uid_user_${seed}`
const password = `Pw${seed}!`
const nickname = `UID测试员${seed}`
const commentText = `questionUid 自动化评论 ${seed}`
const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

async function fetchJson(request, url, options = {}) {
  const response = await request.fetch(url, options)
  expect(response.ok()).toBeTruthy()
  return await response.json()
}

async function getQuestionFixture(request) {
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
  const targetYear = Array.isArray(yearsPayload?.years) ? Number(yearsPayload.years[0]) : 0
  expect(targetYear).toBeGreaterThan(0)

  const listPayload = await fetchJson(
    request,
    `${BACKEND_BASE_URL}/api/v1/questions?year=${targetYear}&limit=1000`
  )
  const items = Array.isArray(listPayload?.items) ? listPayload.items : []
  const targetQuestion = items.find((item) => item?.type === 'choice' && Array.isArray(item?.options) && item.options.length >= 2)
  expect(targetQuestion).toBeTruthy()
  expect(String(targetQuestion.questionUid || '')).not.toBe('')

  return {
    year: targetYear,
    question: targetQuestion
  }
}

async function ensurePracticeMatrix(page, subject) {
  const subjectLabel = SUBJECT_LABEL_MAP[subject]
  if (subjectLabel) {
    await page
      .locator('.subject-switcher .subject-chip')
      .filter({ hasText: subjectLabel })
      .first()
      .click()
  }

  const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
  await practiceButton.click()
  await expect(practiceButton).toHaveClass(/active/)
}

async function openQuestion(page, year, questionId, subject) {
  await page.goto('/')
  await ensurePracticeMatrix(page, subject)
  await page.locator('.q-cell').filter({ hasText: new RegExp(`^${String(year).slice(-2)}\\s*${questionId}$`) }).first().click()
  await expect(page.locator('.drawer.open')).toBeVisible()
}

async function closeDrawer(page) {
  const closeButton = page.locator('.drawer .close-btn').last()
  await closeButton.click()
  await expect(page.locator('.drawer.open')).toBeHidden()
}

async function registerAccount(page) {
  await page.getByRole('button', { name: '立即登录' }).click()
  const loginDialog = page.getByRole('dialog', { name: '登录' })
  await expect(loginDialog).toBeVisible()
  await loginDialog.getByText('立即注册').click()

  const registerDialog = page.getByRole('dialog', { name: '注册' })
  await expect(registerDialog).toBeVisible()
  const inputs = registerDialog.locator('input')
  await inputs.nth(0).fill(nickname)
  await inputs.nth(1).fill(account)
  await inputs.nth(2).fill(password)
  await inputs.nth(3).fill(password)
  await registerDialog.getByRole('button', { name: '注册并登录' }).click()

  await expect(registerDialog).toBeHidden()
  await expect(page.locator('.user-pill .user-name')).toHaveText(nickname)
}

async function getAccessToken(page) {
  return await page.evaluate(() => {
    const raw = sessionStorage.getItem('auth.session.v1')
    if (!raw) return ''
    const parsed = JSON.parse(raw)
    return parsed?.accessToken || ''
  })
}

async function fetchAuthedJson(request, token, path, options = {}) {
  return await fetchJson(request, `${BACKEND_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${token}`
    }
  })
}

test.describe.serial('questionUid 全链路 Edge 测试', () => {
  test('登录态下前端交互与后端业务统一围绕 questionUid', async ({ page, request }) => {
    test.slow()

    const { year, question } = await getQuestionFixture(request)
    const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
    const correctOption = String(question.answer || '').trim()
    const wrongOption = optionKeys.find((key) => key && key !== correctOption) || optionKeys[0]
    expect(wrongOption).toBeTruthy()

    await openQuestion(page, year, question.questionId, question.subject)
    await registerAccount(page)

    await closeDrawer(page)
    await openQuestion(page, year, question.questionId, question.subject)

    await page
      .locator('.option-btn', {
        has: page.locator('.option-key', { hasText: new RegExp(`^${wrongOption}$`) })
      })
      .first()
      .click()
    await page.getByRole('button', { name: '提交答案' }).click()

    await expect(page.locator('.analysis')).toBeVisible()
    await expect(page.getByRole('tab', { name: '讨论' })).toBeVisible()
    await page.getByRole('tab', { name: '讨论' }).click()
    await expect(page.locator('.comments-card')).toBeVisible()

    const fuzzyTagButton = page.locator('.tag-btn', { hasText: /^模糊$/ }).first()
    await fuzzyTagButton.click()
    await expect(fuzzyTagButton).toHaveClass(/active/)

    const collectStar = page.locator('.collect-star').first()
    if (!(await collectStar.evaluate((node) => node.classList.contains('active')))) {
      await collectStar.click()
    }
    await expect(collectStar).toHaveClass(/active/)

    await page.locator('.footer-input').fill(commentText)
    await page.getByRole('button', { name: '发送' }).click()
    await expect(page.locator('.comment-item', { hasText: commentText })).toBeVisible()

    await closeDrawer(page)
    await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
    await expect(page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` }).first()).toBeVisible()

    await page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` }).getByRole('button', { name: '去练习' }).click()
    await expect(page.locator('.drawer.open')).toBeVisible()

    const accessToken = await getAccessToken(page)
    expect(accessToken).not.toBe('')

    await expect
      .poll(async () => {
        const payload = await fetchAuthedJson(request, accessToken, '/api/v1/answers/tags')
        const items = Array.isArray(payload?.items) ? payload.items : []
        return items.find((item) => item.questionUid === question.questionUid)?.tag || ''
      })
      .toBe('模糊')

    const tagUpsertResponse = await fetchAuthedJson(
      request,
      accessToken,
      `/api/v1/answers/${question.questionId}/tag?year=${year}&question_uid=${encodeURIComponent(question.questionUid)}`,
      {
        method: 'PUT',
        data: JSON.stringify({ tag: '不会' }),
        headers: { 'Content-Type': 'application/json' }
      }
    )
    expect(tagUpsertResponse.questionUid).toBe(question.questionUid)

    const submissionReplay = await fetchAuthedJson(request, accessToken, '/api/v1/answers/submit', {
      method: 'POST',
      data: JSON.stringify({
        year,
        question_id: question.questionId,
        question_uid: question.questionUid,
        selected_option: correctOption
      }),
      headers: { 'Content-Type': 'application/json' }
    })
    expect(submissionReplay.questionUid).toBe(question.questionUid)

    const wrongBookReplay = await fetchAuthedJson(
      request,
      accessToken,
      `/api/v1/wrong-book/${question.questionId}?year=${year}&count=3&question_uid=${encodeURIComponent(question.questionUid)}`,
      {
        method: 'POST'
      }
    )
    expect(wrongBookReplay.questionUid).toBe(question.questionUid)

    const tagPayload = await fetchAuthedJson(request, accessToken, '/api/v1/answers/tags')
    const tagItems = Array.isArray(tagPayload?.items) ? tagPayload.items : []
    const questionTags = tagItems.filter((item) => item.questionUid === question.questionUid)
    expect(questionTags).toHaveLength(1)
    expect(questionTags[0].tag).toBe('不会')

    const submissionsPayload = await fetchAuthedJson(request, accessToken, '/api/v1/answers/submissions')
    const submissions = Array.isArray(submissionsPayload?.items) ? submissionsPayload.items : []
    const submissionItem = submissions.find((item) => item.questionUid === question.questionUid)
    expect(submissionItem).toBeTruthy()
    expect(submissionItem.selectedOption).toBe(correctOption)
    expect(Number(submissionItem.attemptCount || 0)).toBeGreaterThanOrEqual(2)

    const wrongBookPayload = await fetchAuthedJson(request, accessToken, '/api/v1/wrong-book')
    const wrongBookItems = Array.isArray(wrongBookPayload?.items) ? wrongBookPayload.items : []
    const wrongBookMatches = wrongBookItems.filter((item) => item.questionUid === question.questionUid)
    expect(wrongBookMatches).toHaveLength(1)
    expect(Number(wrongBookMatches[0].count || 0)).toBeGreaterThanOrEqual(3)

    const commentsPayload = await fetchAuthedJson(
      request,
      accessToken,
      `/api/v1/comments?question_uid=${encodeURIComponent(question.questionUid)}`
    )
    const comments = Array.isArray(commentsPayload?.items) ? commentsPayload.items : []
    const commentItem = comments.find((item) => item.questionUid === question.questionUid && item.content === commentText)
    expect(commentItem).toBeTruthy()

    const statsPayload = await fetchAuthedJson(request, accessToken, '/api/v1/stats/overview')
    expect(Number(statsPayload?.overview?.submittedQuestions || 0)).toBeGreaterThanOrEqual(1)
    expect(Number(statsPayload?.overview?.wrongCollected || 0)).toBeGreaterThanOrEqual(1)

    await closeDrawer(page)
    await page.locator('.user-pill').click()
    const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
    await expect(avatarDialog).toBeVisible()
    await avatarDialog.getByRole('button', { name: '注销账号' }).click()
    await avatarDialog.getByPlaceholder('请输入登录密码').fill(password)
    await avatarDialog.getByRole('button', { name: '确认注销账号' }).click()
    await expect(page.getByRole('button', { name: '登录' })).toBeVisible()
  })
})
