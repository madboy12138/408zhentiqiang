import { expect, test } from '@playwright/test'

const BACKEND_BASE_URL = 'http://127.0.0.1:8000'
const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

function createCredentials() {
  const seed = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  return {
    account: `wrong_book_user_${seed}`,
    password: `Pw${seed}!`,
    nickname: `错题本测试员${seed}`
  }
}

async function fetchJson(request, url, options = {}) {
  const response = await request.fetch(url, options)
  expect(response.ok()).toBeTruthy()
  return await response.json()
}

async function getChoiceFixture(request) {
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
  const years = Array.isArray(yearsPayload?.years) ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0) : []
  expect(years.length).toBeGreaterThan(0)

  for (const year of years) {
    const listPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions?year=${year}&limit=1000`)
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find((item) => item?.type === 'choice' && Array.isArray(item?.options) && item.options.length >= 2)
    if (targetQuestion) {
      return {
        year,
        question: targetQuestion
      }
    }
  }

  throw new Error('未找到可用的选择题测试数据')
}

async function getChoiceFixtures(request, count = 2) {
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
  const years = Array.isArray(yearsPayload?.years) ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0) : []
  expect(years.length).toBeGreaterThan(0)

  const fixtures = []
  const seenQuestionUids = new Set()

  for (const year of years) {
    const listPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions?year=${year}&limit=1000`)
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const choiceItems = items.filter((item) => item?.type === 'choice' && Array.isArray(item?.options) && item.options.length >= 2)

    for (const targetQuestion of choiceItems) {
      const questionUid = String(targetQuestion?.questionUid || '').trim()
      if (!questionUid || seenQuestionUids.has(questionUid)) continue

      seenQuestionUids.add(questionUid)
      fixtures.push({
        year,
        question: targetQuestion
      })

      if (fixtures.length >= count) {
        return fixtures
      }
    }
  }

  throw new Error(`未找到足够的选择题测试数据，期望 ${count} 道`)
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
  const questionButton = page.locator('.q-cell').filter({ hasText: new RegExp(`^${String(year).slice(-2)}\\s*${questionId}$`) }).first()
  await questionButton.waitFor()
  await questionButton.click()
  await expect(page.locator('.drawer.open')).toBeVisible()
}

async function closeDrawer(page) {
  const closeButton = page.locator('.drawer .close-btn').last()
  await closeButton.click()
  await expect(page.locator('.drawer.open')).toBeHidden()
}

async function registerAccount(page, credentials) {
  const loginDialog = page.getByRole('dialog', { name: '登录' })
  await expect(loginDialog).toBeVisible()
  await loginDialog.getByText('立即注册').click()

  const registerDialog = page.getByRole('dialog', { name: '注册' })
  await expect(registerDialog).toBeVisible()
  const inputs = registerDialog.locator('input')
  await inputs.nth(0).fill(credentials.nickname)
  await inputs.nth(1).fill(credentials.account)
  await inputs.nth(2).fill(credentials.password)
  await inputs.nth(3).fill(credentials.password)
  await registerDialog.getByRole('button', { name: '注册并登录' }).click()

  await expect(registerDialog).toBeHidden()
  await expect(page.locator('.user-pill .user-name')).toHaveText(credentials.nickname)
}

function optionButton(page, optionKey) {
  return page
    .locator('.option-btn', {
      has: page.locator('.option-key', { hasText: new RegExp(`^${optionKey}$`) })
    })
    .first()
}

test.describe.serial('错题本出本时机 Edge 测试', () => {
  test('错题回刷后答对会切到正确状态，并且仅支持手动移出错题本', async ({ page, request }) => {
    const credentials = createCredentials()
    const { year, question } = await getChoiceFixture(request)
    const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
    const correctOption = String(question.answer || '').trim()
    const wrongOption = optionKeys.find((key) => key && key !== correctOption) || optionKeys[0]

    expect(correctOption).not.toBe('')
    expect(wrongOption).not.toBe('')

    await openQuestion(page, year, question.questionId, question.subject)
    await page.getByRole('button', { name: '立即登录' }).click()
    await registerAccount(page, credentials)

    await closeDrawer(page)
    await openQuestion(page, year, question.questionId, question.subject)

    await optionButton(page, wrongOption).click()
    await page.getByRole('button', { name: '提交答案' }).click()
    await expect(page.locator('.collect-star')).toHaveClass(/active/)
    await expect(page.locator('.collect-star')).toHaveText('移出错题本')

    await closeDrawer(page)
    await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()

    const wrongCell = page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` }).first()
    await expect(wrongCell).toBeVisible()
    await wrongCell.getByRole('button', { name: '去练习' }).click()
    await expect(page.locator('.drawer.open')).toBeVisible()
    await expect(page.locator('.wrong-group-wrap')).toBeVisible()
    await expect(page.locator('.special-layout')).toHaveCount(0)
    await expect(page.locator('.collect-star')).toHaveText('移出错题本')

    await closeDrawer(page)
    await expect(page.locator('.wrong-group-wrap')).toBeVisible()
    await expect(page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)

    await wrongCell.getByRole('button', { name: '去练习' }).click()
    await expect(page.locator('.drawer.open')).toBeVisible()

    await optionButton(page, correctOption).click()
    await page.getByRole('button', { name: '提交答案' }).click()

    await expect(page.locator('.status-badge')).toHaveText('已做做对')
    await expect(page.locator('.feedback-title')).toContainText('回答正确')
    await expect(page.locator('.wrong-book-graduation-toast')).toHaveCount(0)
    await expect(page.locator('.collect-star')).toHaveClass(/active/)
    await page.locator('.collect-star').click()

    await expect(page.locator('.drawer.open')).toBeHidden()
    await expect(page.locator('.wrong-group-wrap')).toBeVisible()
    await expect(page.locator('.head-count strong')).toHaveText('0')
    await expect(page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` })).toHaveCount(0)
  })

  test('错题本来源的上一题下一题与移出行为都只作用于错题本列表', async ({ page, request }) => {
    const credentials = createCredentials()
    const fixtures = await getChoiceFixtures(request, 2)

    const firstFixture = fixtures[0]
    const secondFixture = fixtures[1]

    const wrongOptionFor = (question) => {
      const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
      const correctOption = String(question.answer || '').trim()
      return optionKeys.find((key) => key && key !== correctOption) || optionKeys[0]
    }

    const firstWrongOption = wrongOptionFor(firstFixture.question)
    const secondWrongOption = wrongOptionFor(secondFixture.question)

    expect(firstWrongOption).not.toBe('')
    expect(secondWrongOption).not.toBe('')

    await openQuestion(page, firstFixture.year, firstFixture.question.questionId, firstFixture.question.subject)
    await page.getByRole('button', { name: '立即登录' }).click()
    await registerAccount(page, credentials)

    await closeDrawer(page)

    await openQuestion(page, firstFixture.year, firstFixture.question.questionId, firstFixture.question.subject)
    await optionButton(page, firstWrongOption).click()
    await page.getByRole('button', { name: '提交答案' }).click()
    await closeDrawer(page)

    await openQuestion(page, secondFixture.year, secondFixture.question.questionId, secondFixture.question.subject)
    await optionButton(page, secondWrongOption).click()
    await page.getByRole('button', { name: '提交答案' }).click()
    await closeDrawer(page)

    await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
    await expect(page.locator('.wrong-group-wrap')).toBeVisible()

    const secondWrongCell = page.locator('.wrong-cell', { hasText: `第 ${secondFixture.question.questionId} 题` }).first()
    await secondWrongCell.getByRole('button', { name: '去练习' }).click()

    await expect(page.locator('.drawer.open')).toBeVisible()
    await expect(page.locator('.wrong-group-wrap')).toBeVisible()
    await expect(page.locator('.special-layout')).toHaveCount(0)
    await expect(page.locator('.drawer .drawer-head h2')).toHaveText(`第 ${secondFixture.question.questionId} 题`)

    await optionButton(page, secondWrongOption).click()
    await page.getByRole('button', { name: '提交答案' }).click()
    await page.getByRole('button', { name: '下一题' }).click()
    await expect(page.locator('.drawer .drawer-head h2')).toHaveText(`第 ${firstFixture.question.questionId} 题`)
    await expect(page.locator('.wrong-group-wrap')).toBeVisible()
    await expect(page.locator('.special-layout')).toHaveCount(0)

    await page.locator('.collect-star').click()
    await expect(page.locator('.drawer.open')).toBeVisible()
    await expect(page.locator('.drawer .drawer-head h2')).toHaveText(`第 ${secondFixture.question.questionId} 题`)
    await expect(page.locator('.wrong-group-wrap')).toBeVisible()
    await expect(page.locator('.wrong-cell', { hasText: `第 ${firstFixture.question.questionId} 题` })).toHaveCount(0)
    await expect(page.locator('.wrong-cell', { hasText: `第 ${secondFixture.question.questionId} 题` })).toHaveCount(1)
  })

  test('切换工作区时会收起全局题目抽屉，避免题目残留到新背景页', async ({ page, request }) => {
    const credentials = createCredentials()
    const { year, question } = await getChoiceFixture(request)
    const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
    const correctOption = String(question.answer || '').trim()
    const wrongOption = optionKeys.find((key) => key && key !== correctOption) || optionKeys[0]

    expect(correctOption).not.toBe('')
    expect(wrongOption).not.toBe('')

    await openQuestion(page, year, question.questionId, question.subject)
    await page.getByRole('button', { name: '立即登录' }).click()
    await registerAccount(page, credentials)

    await closeDrawer(page)
    await openQuestion(page, year, question.questionId, question.subject)
    await optionButton(page, wrongOption).click()
    await page.getByRole('button', { name: '提交答案' }).click()
    await closeDrawer(page)

    await page.locator('.segmented-nav').getByRole('button', { name: '错题本', exact: true }).click()
    const wrongCell = page.locator('.wrong-cell', { hasText: `第 ${question.questionId} 题` }).first()
    await wrongCell.getByRole('button', { name: '去练习' }).click()
    await expect(page.locator('.drawer.open')).toBeVisible()

    await page.locator('.segmented-nav').getByRole('button', { name: '题库', exact: true }).click()
    await expect(page.locator('.drawer.open')).toBeHidden()
    await expect(page.locator('.special-layout')).toBeVisible()
  })
})
