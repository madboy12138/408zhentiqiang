import { expect, test } from '@playwright/test'

const BACKEND_BASE_URL = 'http://127.0.0.1:8000'
const seed = Date.now()
const account = `drawer_layout_${seed}`
const password = `Pw${seed}!`
const nickname = `布局测试员${seed}`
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

async function getChoiceQuestionFixture(request) {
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

async function deleteAccount(page) {
  await closeDrawer(page)
  await page.locator('.user-pill').click()
  const avatarDialog = page.getByRole('dialog', { name: '个人资料' })
  await expect(avatarDialog).toBeVisible()
  await avatarDialog.getByRole('button', { name: '注销账号' }).click()
  await avatarDialog.getByPlaceholder('请输入登录密码').fill(password)
  await avatarDialog.getByRole('button', { name: '确认注销账号' }).click()
  await expect(page.getByRole('button', { name: '登录' })).toBeVisible()
}

test.describe.serial('题目抽屉评论布局 Edge 测试', () => {
  test('评论独立 tab 中的输入框不会遮挡底部上一题下一题操作条', async ({ page, request }) => {
    test.slow()

    const { year, question } = await getChoiceQuestionFixture(request)
    const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
    const selectedOption = optionKeys.find(Boolean) || ''
    expect(selectedOption).not.toBe('')

    await openQuestion(page, year, question.questionId, question.subject)
    await registerAccount(page)

    await closeDrawer(page)
    await openQuestion(page, year, question.questionId, question.subject)

    await page
      .locator('.option-btn', {
        has: page.locator('.option-key', { hasText: new RegExp(`^${selectedOption}$`) })
      })
      .first()
      .click()
    await page.getByRole('button', { name: '提交答案' }).click()
    await expect(page.getByRole('tab', { name: '讨论' })).toBeVisible()
    await page.getByRole('tab', { name: '讨论' }).click()

    const drawerBody = page.locator('.drawer-body')
    const footerInput = page.locator('.comment-footer .footer-input')
    const commentFooter = page.locator('.comment-footer')
    const bottomBar = page.locator('.bottom-action-bar')
    const nextButton = page.locator('.bottom-action-bar .right-actions .nav-btn')

    await expect(footerInput).toBeVisible()
    await drawerBody.evaluate((node) => {
      node.scrollTop = node.scrollHeight
    })
    await footerInput.click()
    await footerInput.fill('布局检查')

    const footerBox = await commentFooter.boundingBox()
    const bottomBarBox = await bottomBar.boundingBox()
    expect(footerBox).toBeTruthy()
    expect(bottomBarBox).toBeTruthy()
    expect(footerBox.y + footerBox.height).toBeLessThanOrEqual(bottomBarBox.y + 2)

    await expect(nextButton).toBeVisible()
    await expect(nextButton).toBeEnabled()

    await deleteAccount(page)
  })
})
