import { expect, test } from '@playwright/test'

function buildQuestionPayload(title) {
  return {
    items: [
      {
        questionUid: '2026-41-os-sync-check',
        questionId: 41,
        year: 2026,
        type: 'subjective',
        subject: 'os',
        title,
        stem: '某算法题的题干预览。',
        analysis: '这里是解析。',
        pointIds: ['OS-1-1'],
        options: [],
        answer: '',
        subQuestions: [{ id: 1, stem: '说明核心思路。' }]
      }
    ]
  }
}

test.describe('题库更新同步 Edge 测试', () => {
  test('收到题库更新事件后会刷新已缓存年份的题目列表', async ({ page }) => {
    await page.route('**/api/v1/questions/years', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ years: [2026] })
      })
    })

    const staleQuestionsHandler = async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(buildQuestionPayload('旧标题：缓存中的题面'))
      })
    }

    await page.route('**/api/v1/questions?*', staleQuestionsHandler)
    await page.goto('/')

    await expect(page.locator('.essay-item').filter({ hasText: '旧标题：缓存中的题面' })).toBeVisible()

    await page.unroute('**/api/v1/questions?*', staleQuestionsHandler)
    await page.route('**/api/v1/questions?*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(buildQuestionPayload('新标题：后台保存后的题面'))
      })
    })

    await Promise.all([
      page.waitForResponse((response) => response.url().includes('/api/v1/questions?') && response.url().includes('year=2026')),
      page.evaluate(() => {
        window.dispatchEvent(
          new CustomEvent('question-bank-updated', {
            detail: { affectedYears: [2026], reason: 'playwright-sync-check' }
          })
        )
      })
    ])

    await expect(page.locator('.essay-item').filter({ hasText: '新标题：后台保存后的题面' })).toBeVisible()
  })
})
