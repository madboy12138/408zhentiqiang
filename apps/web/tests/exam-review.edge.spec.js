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
  getBlankFixture,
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
  const { examCode: fixtureExamCode, year, question } = await loadFixture(request)
  const examCode = String(options.examCode || fixtureExamCode || '408')
  const questionType = String(question?.questionType || '').trim()

  await page.goto(buildExamPath('/mock-exam', examCode))
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await registerAccount(page, credentials)

  await page.locator('.segmented-nav').getByRole('button', { name: '真题模考', exact: true }).click()
  const startButton = page.locator('.hero-panel').getByRole('button', { name: `开始 ${year} 年`, exact: true })
  if (!(await startButton.isVisible().catch(() => false))) {
    await page.locator('.year-sidebar').getByRole('button', { name: new RegExp(String(year)) }).first().click()
  }
  await startButton.click()
  await expect(page.locator('.exam-shell')).toBeVisible()

  await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
  if (questionType === 'blank') {
    const formulaInput = page.locator('.exam-question-panel math-field.formula-input').first()
    await expect(formulaInput).toBeVisible()
    await formulaInput.evaluate((node, value) => {
      node.value = value
      node.dispatchEvent(new Event('input', { bubbles: true, composed: true }))
    }, options.blankAnswer || 'x+y')
  } else {
    const wrongOption = findWrongOption(question)
    expect(wrongOption).toBeTruthy()
    await page.getByRole('button', { name: new RegExp(`^${String(wrongOption?.key || '').toUpperCase()}`) }).click()
  }
  await expect(page.locator('.save-status')).toContainText('已自动保存')

  await page.getByRole('button', { name: '交卷' }).click()
  await page.getByRole('dialog', { name: '确认交卷？' }).getByRole('button', { name: '交卷', exact: true }).click()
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
    examCode,
    year,
    question
  }
}

async function getReviewLayoutMetrics(page) {
  return await page.evaluate(() => {
    const toRect = (element) => {
      if (!element) return null
      const rect = element.getBoundingClientRect()
      return {
        top: rect.top,
        bottom: rect.bottom,
        left: rect.left,
        right: rect.right
      }
    }

    const blockTitles = ['题干', '你的答案', '标准答案', '等价答案', '解析']
    const blocks = Array.from(document.querySelectorAll('.workspace-flow .review-block'))
    const findBlock = (title) => blocks.find((node) => node.querySelector('h4')?.textContent?.trim() === title)

    return {
      headings: blocks.map((node) => node.querySelector('h4')?.textContent?.trim() || ''),
      stem: toRect(findBlock('题干')),
      yourAnswer: toRect(findBlock('你的答案')),
      standardAnswer: toRect(findBlock('标准答案')),
      equivalentAnswer: toRect(findBlock('等价答案')),
      analysis: toRect(findBlock('解析')),
      footer: toRect(document.querySelector('.workspace-actions')),
      expected: blockTitles
    }
  })
}

async function getDisplayFormulaMetrics(page) {
  return await page.evaluate(() => {
    return Array.from(document.querySelectorAll('.workspace-flow .katex-display')).map((node) => {
      const style = window.getComputedStyle(node)
      return {
        overflowX: style.overflowX,
        overflowY: style.overflowY,
        clientHeight: node.clientHeight,
        scrollHeight: node.scrollHeight
      }
    })
  })
}

function getReviewBlockLocator(page, title) {
  return page.locator('.workspace-flow .review-block').filter({
    has: page.getByRole('heading', { name: title, exact: true })
  }).first()
}

test.describe.serial('Edge 考后复盘', () => {
  test('交卷后可以进入考试复盘并加入错题本', async ({ page, request }) => {
    const { credentials, token, question } = await openExamReview(page, request)

    const wrongBookBefore = await fetchAuthedJson(request, token, buildExamApiPath('/api/v1/wrong-book'))
    expect(Array.isArray(wrongBookBefore?.items)).toBeTruthy()
    expect(wrongBookBefore.items.some((item) => item.questionUid === question.questionUid)).toBeFalsy()

    await expect(page.locator('.page-back-btn')).toBeVisible()
    await expect(page.locator('.review-workspace-shell-list')).toBeVisible()
    expect(await page.locator('.review-list-item').count()).toBeGreaterThan(1)
    await expect(page.locator('.analysis-block')).toBeVisible()
    await expect(page.locator('.workspace-actions')).toBeVisible()
    await expect(page.getByRole('button', { name: /一键加入 .*客观错题/ })).toHaveCount(0)
    await page.getByRole('button', { name: '加入错题本', exact: true }).click()
    await expect(page.getByRole('button', { name: '已加入错题本', exact: true })).toBeVisible()

    const wrongBookPayload = await fetchAuthedJson(request, token, buildExamApiPath('/api/v1/wrong-book'))
    expect(Array.isArray(wrongBookPayload?.items)).toBeTruthy()
    expect(wrongBookPayload.items.some((item) => item.questionUid === question.questionUid)).toBeTruthy()

    await page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true }).click()
    await expect(page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)

    await deleteAccountByApi(request, token, credentials.password)
  })

  test('填空题复盘布局保持顺序且不被 footer 覆盖', async ({ page, request }) => {
    const { credentials, token, question } = await openExamReview(page, request, {
      fixtureLoader: getBlankFixture,
      clickReviewEntry: false,
      viewport: { width: 1440, height: 960 }
    })

    await page.getByRole('button', { name: '仅查看错题解析' }).click()
    await expect(page.locator('.exam-review-view')).toBeVisible()
    await page.locator('.review-list-item', { hasText: `第 ${question.questionId} 题` }).click()
    await expect(page.locator('.review-list-item.active')).toContainText(`第 ${question.questionId} 题`)
    await getReviewBlockLocator(page, '解析').scrollIntoViewIfNeeded()

    const layout = await getReviewLayoutMetrics(page)
    expect(layout.headings.slice(0, layout.expected.length)).toEqual(layout.expected)
    expect(layout.stem).toBeTruthy()
    expect(layout.yourAnswer).toBeTruthy()
    expect(layout.standardAnswer).toBeTruthy()
    expect(layout.equivalentAnswer).toBeTruthy()
    expect(layout.analysis).toBeTruthy()
    expect(layout.footer).toBeTruthy()

    const orderedRects = [
      layout.stem,
      layout.yourAnswer,
      layout.standardAnswer,
      layout.equivalentAnswer,
      layout.analysis
    ]

    for (let index = 1; index < orderedRects.length; index += 1) {
      expect(orderedRects[index].top).toBeGreaterThanOrEqual(orderedRects[index - 1].bottom - 1)
    }
    expect(layout.footer.top).toBeGreaterThan(layout.analysis.bottom + 4)

    const formulaMetrics = await getDisplayFormulaMetrics(page)
    expect(formulaMetrics.length).toBeGreaterThan(0)
    formulaMetrics.forEach((item) => {
      expect(item.overflowX).toBe('auto')
      expect(item.overflowY).toBe('hidden')
      expect(item.scrollHeight - item.clientHeight).toBeLessThanOrEqual(4)
    })

    await expect(page.getByRole('button', { name: '加入错题本', exact: true })).toBeVisible()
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
    const startButton = page.locator('.hero-panel').getByRole('button', { name: `开始 ${year} 年`, exact: true })
    if (!(await startButton.isVisible().catch(() => false))) {
      await page.locator('.year-sidebar').getByRole('button', { name: new RegExp(String(year)) }).first().click()
    }
    await startButton.click()
    await expect(page.locator('.exam-shell')).toBeVisible()

    await page.getByRole('button', { name: `第 ${question.questionId} 题` }).click()
    await page.locator('.exam-subjective-input').fill('主观题测试作答内容')
    await expect(page.locator('.save-status')).toContainText('已自动保存')

    await page.getByRole('button', { name: '交卷' }).click()
    await page.getByRole('dialog', { name: '确认交卷？' }).getByRole('button', { name: '交卷', exact: true }).click()
    await expect(page.locator('.exam-result-view')).toBeVisible()

    const token = await getAccessToken(page)
    expect(token).toBeTruthy()
    const sessionId = Number(page.url().match(/\/mock-exam\/result\/(\d+)/)?.[1] || 0)
    expect(sessionId).toBeGreaterThan(0)

    const subjectiveArchiveSection = page.locator('.subjective-archive-section')
    const subjectiveArchiveEntry = page.getByRole('button', {
      name: `查看 ${year} 年第 ${question.questionId} 题全卷解析`
    })
    await expect(subjectiveArchiveSection).toBeVisible()
    await expect(subjectiveArchiveSection).toContainText('主观题结果')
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
