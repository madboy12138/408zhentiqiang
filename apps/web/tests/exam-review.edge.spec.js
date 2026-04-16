import { expect, test } from '@playwright/test'
import {
  buildBackendUrl,
  buildExamApiPath,
  buildExamPath,
  createCredentials,
  deleteAccountByApi,
  fetchAuthedJson,
  fetchJson,
  getAccessToken,
  getChoiceFixture,
  getSubjectiveFixture,
  registerAccount
} from './helpers/userSession'
import { completeSubjectiveGradingInBackend } from './helpers/examSession'

function findWrongOption(question) {
  const correctAnswer = String(question.answer || '').toUpperCase()
  return (
    Array.isArray(question.options) &&
    question.options.find((item) => String(item?.key || '').toUpperCase() !== correctAnswer)
  )
}

function stripMarkdownText(value) {
  return String(value || '')
    .replace(/!\[[^\]]*]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)]\([^)]*\)/g, '$1')
    .replace(/[`*_>#~-]/g, ' ')
    .replace(/\$+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

async function expectReviewQuestionUid(page, questionUid) {
  await expect.poll(() => new URL(page.url()).searchParams.get('questionUid') || '').toBe(questionUid)
}

async function getCompactChoiceFixture(request) {
  const yearsPayload = await fetchJson(request, buildBackendUrl('/api/v1/questions/years', { examCode: '408' }))
  const years = Array.isArray(yearsPayload?.years)
    ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0)
    : []

  for (const year of years) {
    const listPayload = await fetchJson(request, buildBackendUrl('/api/v1/questions', { examCode: '408', year, limit: 1000 }))
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const question = items.find((item) => {
      if (String(item?.questionType || '') !== 'choice' || !Array.isArray(item?.options) || item.options.length < 2 || item.options.length > 4) {
        return false
      }
      return item.options.every((option) => stripMarkdownText(option?.text).length > 0 && stripMarkdownText(option?.text).length <= 18)
    })

    if (question) {
      return { year, question }
    }
  }

  return await getChoiceFixture(request)
}

async function openExamReview(page, request, options = {}) {
  if (options.viewport) {
    await page.setViewportSize(options.viewport)
  }

  const credentials = createCredentials(options.accountPrefix || 'edge_exam_review_user', options.nicknamePrefix || '复盘测试员')
  const loadFixture = options.fixtureLoader || getChoiceFixture
  const { year, question } = await loadFixture(request)
  const wrongOption = findWrongOption(question)

  expect(wrongOption).toBeTruthy()

  await page.goto(buildExamPath('/mock-exam'))
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await registerAccount(page, credentials)

  await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
  const startButton = page.locator('.hero-panel').getByRole('button', { name: `开始 ${year} 年模考`, exact: true })
  if (!(await startButton.isVisible().catch(() => false))) {
    await page.locator('.year-sidebar').getByRole('button', { name: new RegExp(String(year)) }).first().click()
  }
  await startButton.click()
  await expect(page.locator('.exam-shell')).toBeVisible()

  await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
  await page.getByRole('button', { name: new RegExp(`^${String(wrongOption?.key || '').toUpperCase()}`) }).click()
  await expect(page.locator('.save-status')).toContainText('已自动保存')

  await page.getByRole('button', { name: '交卷' }).click()
  await page.getByRole('button', { name: '确认交卷' }).click()
  await expect(page.locator('.exam-result-view')).toBeVisible()
  if (options.clickReviewEntry !== false) {
    await page.getByRole('button', { name: options.reviewEntryButtonName || '仅查看错题解析' }).click()
    await expect(page.locator('.exam-review-view')).toBeVisible()
  }

  const token = await getAccessToken(page)
  expect(token).toBeTruthy()

  return {
    credentials,
    token,
    year,
    question
  }
}

test.describe.serial('Edge 考后复盘', () => {
  test('交卷后可以进入考试复盘并加入错题本', async ({ page, request }) => {
    const { credentials, token, question } = await openExamReview(page, request)

    const wrongBookBefore = await fetchAuthedJson(request, token, buildExamApiPath('/api/v1/wrong-book'))
    expect(Array.isArray(wrongBookBefore?.items)).toBeTruthy()
    expect(wrongBookBefore.items.some((item) => item.questionUid === question.questionUid)).toBeFalsy()

    await expect(page.getByRole('button', { name: '返回考试结果' })).toBeVisible()
    await expect(page.locator('.review-list-item').first()).toContainText(`第 ${question.questionId} 题`)
    await expect(page.locator('.review-list-item.active .review-item-status')).toContainText('错误')
    await expect(page.locator('.review-list-item.active .result-dot.wrong')).toBeVisible()
    await expect(page.locator('.analysis-block')).toBeVisible()
    await expect(page.locator('.workspace-actions')).toBeVisible()
    await expect(page.getByText('仅加入已作答且判错的客观题；主观题、未答题和正确题不会加入错题本。')).toBeVisible()

    await page.getByRole('button', { name: '一键加入 1 道客观错题', exact: true }).click()
    await expect(page.getByRole('button', { name: '客观错题已全部加入', exact: true })).toBeVisible()

    const wrongBookPayload = await fetchAuthedJson(request, token, buildExamApiPath('/api/v1/wrong-book'))
    expect(Array.isArray(wrongBookPayload?.items)).toBeTruthy()
    expect(wrongBookPayload.items.some((item) => item.questionUid === question.questionUid)).toBeTruthy()

    await page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true }).click()
    await expect(page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)

    await deleteAccountByApi(request, token, credentials.password)
  })

  test('结果页客观题方格可以直达全卷解析中的对应题目', async ({ page, request }) => {
    const { credentials, token, year, question } = await openExamReview(page, request, {
      clickReviewEntry: false
    })

    await page
      .getByRole('button', { name: `查看 ${year} 年第 ${question.questionId} 题全卷解析` })
      .click()
    await expect(page.locator('.exam-review-view')).toBeVisible()
    await expectReviewQuestionUid(page, question.questionUid)
    await expect(page.locator('.review-list-item.active')).toContainText(`第 ${question.questionId} 题`)

    await deleteAccountByApi(request, token, credentials.password)
  })

  test('结果页和复盘页会纳入主观题', async ({ page, request }) => {
    test.setTimeout(180_000)
    const credentials = createCredentials('edge_exam_review_subjective_user', '主观复盘员')
    const { year, question } = await getSubjectiveFixture(request)

    await page.goto(buildExamPath('/mock-exam'))
    await page.getByRole('button', { name: '登录', exact: true }).click()
    await registerAccount(page, credentials)

    await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
    const startButton = page.locator('.hero-panel').getByRole('button', { name: `开始 ${year} 年模考`, exact: true })
    if (!(await startButton.isVisible().catch(() => false))) {
      await page.locator('.year-sidebar').getByRole('button', { name: new RegExp(String(year)) }).first().click()
    }
    await startButton.click()
    await expect(page.locator('.exam-shell')).toBeVisible()

    await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
    await page.locator('.exam-subjective-input').fill('主观题测试作答内容')
    await expect(page.locator('.save-status')).toContainText('已自动保存')

    await page.getByRole('button', { name: '交卷' }).click()
    await page.getByRole('button', { name: '确认交卷' }).click()
    await expect(page.locator('.exam-result-view')).toBeVisible()

    const token = await getAccessToken(page)
    expect(token).toBeTruthy()
    const sessionId = Number(page.url().match(/\/mock-exam\/result\/(\d+)/)?.[1] || 0)
    expect(sessionId).toBeGreaterThan(0)

    const subjectiveSummaryCard = page.locator('.summary-card').filter({ hasText: '主观题待复盘' }).first()
    const subjectiveArchiveEntry = page.getByRole('button', {
      name: `查看 ${year} 年第 ${question.questionId} 题全卷解析`
    })
    await expect(subjectiveSummaryCard).toBeVisible()
    await expect(subjectiveArchiveEntry).toBeVisible()
    completeSubjectiveGradingInBackend(sessionId)

    const resultPayload = await fetchAuthedJson(
      request,
      token,
      buildExamApiPath(`/api/v1/exams/sessions/${sessionId}/result`)
    )
    const reviewPayload = await fetchAuthedJson(
      request,
      token,
      buildExamApiPath(`/api/v1/exams/sessions/${sessionId}/review`, { scope: 'all' })
    )

    expect(Array.isArray(resultPayload?.subjectiveItems)).toBeTruthy()
    expect(resultPayload.subjectiveItems.some((item) => item.questionUid === question.questionUid)).toBeTruthy()
    expect(Array.isArray(reviewPayload?.items)).toBeTruthy()
    expect(reviewPayload.items.some((item) => item.questionUid === question.questionUid)).toBeTruthy()
    await deleteAccountByApi(request, token, credentials.password)
  })
})
