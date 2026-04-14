import { expect, test } from '@playwright/test'
import { BACKEND_BASE_URL } from './helpers/backendRuntime.js'
import { buildExamApiPath, buildExamPath } from './helpers/userSession'

const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}
const SUBJECTIVE_FIXTURE_YEAR = 2026

function createCredentials() {
  const seed = `${Date.now()}${Math.floor(Math.random() * 1000)}`
  return {
    account: `subjective_user_${seed}`,
    password: `Pw${seed}!`,
    nickname: `主观题测试员${seed}`
  }
}

async function fetchJson(request, url, options = {}) {
  const response = await request.fetch(url, options)
  expect(response.ok()).toBeTruthy()
  return await response.json()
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

async function getSubjectiveFixture(request) {
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}${buildExamApiPath('/api/v1/questions/years')}`)
  const years = Array.isArray(yearsPayload?.years) ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0) : []
  const candidateYears = years.filter((year) => year === SUBJECTIVE_FIXTURE_YEAR)
  expect(candidateYears.length).toBeGreaterThan(0)

  for (const year of candidateYears) {
    const listPayload = await fetchJson(
      request,
      `${BACKEND_BASE_URL}${buildExamApiPath('/api/v1/questions', { year, limit: 1000 })}`
    )
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find(
      (item) =>
        String(item?.questionType || item?.type || '') !== 'choice' &&
        (item?.gradingRubric?.subQuestions?.length || 0) > 0
    )
    if (targetQuestion) {
      return {
        year,
        question: {
          ...targetQuestion,
          subject: String(targetQuestion?.section || targetQuestion?.subject || '')
        }
      }
    }
  }

  throw new Error(`未找到 ${SUBJECTIVE_FIXTURE_YEAR} 年已配置评分依据的主观题测试数据`)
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

async function openSubjectiveQuestion(page, year, questionId, subject) {
  await page.goto(buildExamPath('/practice'))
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

async function getAccessToken(page) {
  return await page.evaluate(() => {
    const raw = sessionStorage.getItem('auth.session.v1')
    if (!raw) return ''
    const parsed = JSON.parse(raw)
    return parsed?.accessToken || ''
  })
}

test.describe.serial('主观题作答 Edge 测试', () => {
  test('主观题可提交并在刷新后恢复最近一次作答', async ({ page, request }) => {
    const credentials = createCredentials()
    const { year, question } = await getSubjectiveFixture(request)
    const subjectiveAnswer = `1. 先列出关键步骤。\n2. 再给出结论 ${Date.now()}`

    await openSubjectiveQuestion(page, year, question.questionId, question.subject)
    await page.getByRole('button', { name: '立即登录' }).click()
    await registerAccount(page, credentials)

    await closeDrawer(page)
    await openSubjectiveQuestion(page, year, question.questionId, question.subject)

    const answerInput = page.locator('.essay-input')
    await answerInput.fill(subjectiveAnswer)
    await expect(page.getByRole('button', { name: '提交作答' })).toBeEnabled()
    await page.getByRole('button', { name: '提交作答' }).click()

    await expect(page.locator('.subjective-latest-card')).toContainText(subjectiveAnswer)
    await expect(page.getByRole('tab', { name: '讨论' })).toBeVisible()

    const accessToken = await getAccessToken(page)
    expect(accessToken).not.toBe('')

    await expect
      .poll(async () => {
        const payload = await fetchAuthedJson(request, accessToken, buildExamApiPath('/api/v1/answers/submissions'))
        const items = Array.isArray(payload?.items) ? payload.items : []
        const currentItem = items.find((item) => item.questionUid === question.questionUid)
        return currentItem?.subjectiveAnswer || ''
      })
      .toBe(subjectiveAnswer)

    await page.reload()
    await ensurePracticeMatrix(page, question.subject)
    await page.locator('.q-cell').filter({ hasText: new RegExp(`^${String(year).slice(-2)}\\s*${question.questionId}$`) }).first().click()

    await expect(page.locator('.drawer.open')).toBeVisible()
    await expect(page.locator('.subjective-latest-card')).toContainText(subjectiveAnswer)
    await expect(page.locator('.essay-input')).toHaveValue(subjectiveAnswer)
    await expect(page.getByRole('tab', { name: '讨论' })).toBeVisible()
  })

  test('主观题草稿在刷新后会自动保留', async ({ page, request }) => {
    const credentials = createCredentials()
    const { year, question } = await getSubjectiveFixture(request)
    const draftAnswer = `草稿：先写思路，再补细节 ${Date.now()}`

    await openSubjectiveQuestion(page, year, question.questionId, question.subject)
    await page.getByRole('button', { name: '立即登录' }).click()
    await registerAccount(page, credentials)

    await closeDrawer(page)
    await openSubjectiveQuestion(page, year, question.questionId, question.subject)

    await page.locator('.essay-input').fill(draftAnswer)
    await page.reload()
    await ensurePracticeMatrix(page, question.subject)
    await page.locator('.q-cell').filter({ hasText: new RegExp(`^${String(year).slice(-2)}\\s*${question.questionId}$`) }).first().click()

    await expect(page.locator('.drawer.open')).toBeVisible()
    await expect(page.locator('.essay-input')).toHaveValue(draftAnswer)
    await expect(page.locator('.subjective-latest-card')).toHaveCount(0)
  })
})
