import { expect, test } from '@playwright/test'

function buildQuestionItem(overrides = {}) {
  return {
    questionUid: 'q_year_state_edge_test',
    year: 2026,
    questionId: 42,
    type: 'subjective',
    subject: 'ds',
    title: '加载态测试大题',
    stem: '这是一个用于加载态测试的题干。',
    analysis: '这是一个用于加载态测试的解析。',
    pointIds: ['DS-1-1'],
    options: [],
    answer: '',
    subQuestions: [{ id: 1, stem: '请说明时间复杂度。', answer: '' }],
    ...overrides
  }
}

test.describe.serial('按年份页请求状态 Edge 测试', () => {
  test('年份目录加载失败时会展示错误提示并允许重试', async ({ page }) => {
    let yearRequestCount = 0

    await page.route('**/api/v1/questions/years', async (route) => {
      yearRequestCount += 1
      if (yearRequestCount === 1) {
        await route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ detail: '年份目录暂时不可用' })
        })
        return
      }

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ years: [2026] })
      })
    })

    await page.route('**/api/v1/questions?*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [buildQuestionItem()]
        })
      })
    })

    await page.goto('/')

    await expect(page.getByText('年份目录加载失败')).toBeVisible()
    await expect(page.getByText('年份目录暂时不可用')).toBeVisible()

    await page.getByRole('button', { name: '重新获取' }).click()

    await expect(page.getByRole('tab', { name: '2026' })).toBeVisible()
    await expect(page.getByText('年份目录加载失败')).toBeHidden()
  })

  test('当前年份题库加载失败时会展示清晰错误态并允许重试', async ({ page }) => {
    let questionRequestCount = 0

    await page.route('**/api/v1/questions/years', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ years: [2026] })
      })
    })

    await page.route('**/api/v1/questions?*', async (route) => {
      questionRequestCount += 1
      if (questionRequestCount <= 2) {
        await route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ detail: '2026 年题库暂时不可用' })
        })
        return
      }

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [buildQuestionItem()]
        })
      })
    })

    await page.goto('/')

    await expect(page.getByText('2026 年题库加载失败')).toBeVisible({ timeout: 2000 })
    await expect(page.locator('.question-panel').getByText('2026 年题库暂时不可用')).toBeVisible({ timeout: 2000 })

    await page.locator('.question-panel').getByRole('button', { name: '重新加载' }).click()

    await expect(page.getByText('加载态测试大题')).toBeVisible()
    await expect(page.getByText('2026 年题库加载失败')).toBeHidden()
  })
})
