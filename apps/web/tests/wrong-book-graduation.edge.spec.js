import { expect, test } from '@playwright/test'
import { BACKEND_BASE_URL } from './helpers/backendRuntime.js'
import { buildExamApiPath, buildExamPath, deleteAccountByApi, registerAccountByApi, writeAuthSessionToPage } from './helpers/userSession'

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
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}${buildExamApiPath('/api/v1/questions/years')}`)
  const years = Array.isArray(yearsPayload?.years) ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0) : []
  expect(years.length).toBeGreaterThan(0)

  for (const year of years) {
    const listPayload = await fetchJson(
      request,
      `${BACKEND_BASE_URL}${buildExamApiPath('/api/v1/questions', { year, limit: 1000 })}`
    )
    const items = Array.isArray(listPayload?.items) ? listPayload.items : []
    const targetQuestion = items.find(
      (item) => String(item?.questionType || item?.type || '') === 'choice' && Array.isArray(item?.options) && item.options.length >= 2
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

  throw new Error('未找到可用的选择题测试数据')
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
    await page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true }).click()

    const wrongItem = page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` }).first()
    await expect(wrongItem).toBeVisible()
    await wrongItem.getByRole('button', { name: '复盘本题' }).click()
    await expect(page.locator('.wrong-book-review-view')).toBeVisible()
    await expect(page.locator('.wrong-book-review-workspace')).toBeVisible()
    await expect(page.locator('.special-layout')).toHaveCount(0)
    await expect(page.getByRole('button', { name: '移出错题本' })).toBeVisible()

    await page.getByRole('button', { name: '返回错题列表' }).click()
    await expect(page.locator('.wrong-book-page')).toBeVisible()
    await expect(page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)

    await page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` }).first().getByRole('button', { name: '复盘本题' }).click()
    await expect(page.locator('.wrong-book-review-view')).toBeVisible()

    await optionButton(page, correctOption).click()
    await page.getByRole('button', { name: '提交答案' }).click()

    await expect(page.locator('.wrong-book-chip.status-mastered')).toContainText('已掌握')
    await expect(page.locator('.feedback-title')).toContainText('回答正确')
    await expect(page.locator('.wrong-book-graduation-toast')).toHaveCount(0)
    await page.getByRole('button', { name: '移出错题本' }).click()

    await expect(page.locator('.wrong-book-page')).toBeVisible()
    await expect(page.locator('.wrong-book-summary-stats strong')).toHaveText('0')
    await expect(page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` })).toHaveCount(0)

    await page.reload()
    await page.locator('.segmented-nav').getByRole('button', { name: '错题复盘', exact: true }).click()
    await expect(page.locator('.wrong-book-summary-stats strong')).toHaveText('0')
    await expect(page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` })).toHaveCount(0)
  })

  test('错题复盘里的页面返回与浏览器后退保持一致', async ({ page, request }) => {
    const credentials = createCredentials()
    const { year, question } = await getChoiceFixture(request)
    const authPayload = await registerAccountByApi(request, credentials)
    await writeAuthSessionToPage(page, authPayload)

    await fetchJson(request, `${BACKEND_BASE_URL}${buildExamApiPath(`/api/v1/wrong-book/${question.questionUid}`, { count: 1 })}`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${authPayload.accessToken}`
      }
    })

    await page.goto(buildExamPath('/wrong-book'))
    await expect(page.locator('.wrong-book-page')).toBeVisible()

    await page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` }).first().getByRole('button', { name: '复盘本题' }).click()
    await expect(page.locator('.wrong-book-review-view')).toBeVisible()

    await page.getByRole('button', { name: '返回错题列表' }).click()
    await expect(page.locator('.wrong-book-page')).toBeVisible()
    await expect(page.locator('.wrong-book-item', { hasText: `第 ${question.questionId} 题` })).toHaveCount(1)

    await page.goBack()
    await expect(page.locator('.special-layout')).toBeVisible()
    await expect(page).toHaveURL(/\/practice(?:\?.*)?$/)

    await page.goForward()
    await expect(page.locator('.wrong-book-page')).toBeVisible()
    await expect(page).toHaveURL(/\/wrong-book(?:\?.*)?$/)

    await page.goto(buildExamPath('/practice'))
    await page.goto(buildExamPath(`/wrong-book/review?section=${question.subject}&questionUid=${question.questionUid}`))
    await expect(page.locator('.wrong-book-review-view')).toBeVisible()

    await page.getByRole('button', { name: '返回错题列表' }).click()
    await expect(page.locator('.wrong-book-page')).toBeVisible()
    await expect
      .poll(() => new URL(page.url()).searchParams.get('section') || '')
      .toBe(question.subject)

    await page.goBack()
    await expect(page.locator('.special-layout')).toBeVisible()
    await expect(page).toHaveURL(/\/practice(?:\?.*)?$/)
  })

  test('普通练题提交失败后保留结果态并可重试同步', async ({ page, request }) => {
    const credentials = createCredentials()
    const { year, question } = await getChoiceFixture(request)
    const optionKeys = Array.isArray(question.options) ? question.options.map((item) => String(item?.key || '').trim()) : []
    const selectedOption = optionKeys[0] || String(question.answer || '').trim()
    const authPayload = await registerAccountByApi(request, credentials)
    let failFirstSubmit = true

    try {
      await page.route('**/api/v1/answers/submit', async (route) => {
        if (failFirstSubmit) {
          failFirstSubmit = false
          await route.fulfill({
            status: 500,
            contentType: 'application/json',
            body: JSON.stringify({ detail: '提交答案暂时失败，请稍后重试' })
          })
          return
        }
        await route.continue()
      })

      await writeAuthSessionToPage(page, authPayload, '/practice')
      await openQuestion(page, year, question.questionId, question.subject)

      await optionButton(page, selectedOption).click()
      await page.getByRole('button', { name: '提交答案' }).click()

      await expect(page.locator('.feedback')).toContainText(selectedOption)
      await expect(page.locator('.submission-sync-tip')).toContainText('提交答案暂时失败，请稍后重试')
      await expect(page.getByRole('button', { name: '重试' })).toBeVisible()

      await page.getByRole('button', { name: '重试' }).click()
      await expect(page.locator('.submission-sync-tip')).toContainText('答案已同步')

      const submissions = await fetchJson(request, `${BACKEND_BASE_URL}${buildExamApiPath('/api/v1/answers/submissions')}`, {
        headers: {
          Authorization: `Bearer ${authPayload.accessToken}`
        }
      })
      const currentItem = Array.isArray(submissions?.items)
        ? submissions.items.find((item) => item.questionUid === question.questionUid)
        : null
      expect(currentItem?.selectedOption).toBe(selectedOption)
    } finally {
      await deleteAccountByApi(request, authPayload.accessToken, credentials.password).catch(() => {})
    }
  })

  test('错题本加入与移出失败会回滚 UI，后续真实成功会清理错误态', async ({ page, request }) => {
    const credentials = createCredentials()
    const { year, question } = await getChoiceFixture(request)
    const authPayload = await registerAccountByApi(request, credentials)
    let failFirstAdd = true
    let failFirstRemove = true

    try {
      await page.route('**/api/v1/wrong-book/**', async (route) => {
        const method = route.request().method()
        if (method === 'POST' && failFirstAdd) {
          failFirstAdd = false
          await route.fulfill({
            status: 500,
            contentType: 'application/json',
            body: JSON.stringify({ detail: '加入错题本暂时失败' })
          })
          return
        }
        if (method === 'DELETE' && failFirstRemove) {
          failFirstRemove = false
          await route.fulfill({
            status: 500,
            contentType: 'application/json',
            body: JSON.stringify({ detail: '移出错题本暂时失败' })
          })
          return
        }
        await route.continue()
      })

      await writeAuthSessionToPage(page, authPayload, '/practice')
      await openQuestion(page, year, question.questionId, question.subject)

      const wrongBookToggle = page.locator('.collect-star')
      await expect(wrongBookToggle).toContainText('加入错题本')

      await wrongBookToggle.click()
      await expect(wrongBookToggle).toContainText('加入错题本')
      await expect(wrongBookToggle).toHaveClass(/error/)
      await expect(wrongBookToggle).toHaveAttribute('title', '加入错题本暂时失败')

      await wrongBookToggle.click()
      await expect(wrongBookToggle).toContainText('移出错题本')
      await expect(wrongBookToggle).not.toHaveClass(/error/)

      await wrongBookToggle.click()
      await expect(wrongBookToggle).toContainText('移出错题本')
      await expect(wrongBookToggle).toHaveClass(/error/)
      await expect(wrongBookToggle).toHaveAttribute('title', '移出错题本暂时失败')

      await wrongBookToggle.click()
      await expect(wrongBookToggle).toContainText('加入错题本')
      await expect(wrongBookToggle).not.toHaveClass(/error/)
    } finally {
      await deleteAccountByApi(request, authPayload.accessToken, credentials.password).catch(() => {})
    }
  })
})
