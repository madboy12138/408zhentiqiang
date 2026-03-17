import { expect, test } from '@playwright/test'

function buildQuestionItem(overrides = {}) {
  return {
    questionUid: 'q_year_filter_edge_test',
    year: 2026,
    questionId: 1,
    type: 'choice',
    subject: 'ds',
    title: '年份筛选测试题',
    stem: '这是一个用于年份筛选测试的题干。',
    analysis: '这是一个用于年份筛选测试的解析。',
    pointIds: ['DS-1-1'],
    options: ['A', 'B', 'C', 'D'],
    answer: 'A',
    subQuestions: [],
    ...overrides
  }
}

test.describe.serial('年份页筛选 Edge 测试', () => {
  test('年份页状态筛选为单击即筛选，并支持回到全部', async ({ page }) => {
    await page.route('**/api/v1/questions/years', async (route) => {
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
          items: [
            buildQuestionItem({
              questionUid: 'q_year_filter_choice',
              questionId: 1,
              type: 'choice',
              title: '年份筛选测试选择题'
            }),
            buildQuestionItem({
              questionUid: 'q_year_filter_essay',
              questionId: 41,
              type: 'subjective',
              title: '年份筛选测试大题',
              options: [],
              answer: '',
              subQuestions: [{ id: 1, stem: '请说明筛选逻辑。', answer: '' }]
            })
          ]
        })
      })
    })

    await page.goto('/')

    await expect(page.getByRole('button', { name: '高亮模式' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: '纯筛选' })).toHaveCount(0)
    await expect(page.locator('.objective-grid .q-cell')).toHaveCount(1)
    await expect(page.locator('.essay-list .essay-item')).toHaveCount(1)

    await page.locator('.sticky-stats').getByRole('button', { name: /熟练/ }).click()
    await expect(page.locator('.question-panel').getByText('当前年份暂无“熟练”状态的题目。')).toBeVisible()

    await page.locator('.sticky-stats').getByRole('button', { name: /全部/ }).click()
    await expect(page.locator('.objective-grid .q-cell')).toHaveCount(1)
    await expect(page.locator('.essay-list .essay-item')).toHaveCount(1)

    await page.locator('.sticky-stats').getByRole('button', { name: /未做/ }).click()
    await expect(page.locator('.objective-grid .q-cell')).toHaveCount(1)
    await expect(page.locator('.essay-list .essay-item')).toHaveCount(1)
  })
})
