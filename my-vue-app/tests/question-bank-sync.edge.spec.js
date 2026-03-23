import { expect, test } from '@playwright/test'
const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

function buildQuestionPayload(stem) {
  return {
    items: [
      {
        questionUid: '2026-41-os-sync-check',
        questionId: 41,
        year: 2026,
        type: 'subjective',
        subject: 'os',
        title: '同步测试题',
        stem,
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
        body: JSON.stringify(buildQuestionPayload('旧题干：缓存中的题面'))
      })
    }

    await page.route('**/api/v1/questions?*', staleQuestionsHandler)
    await page.goto('/')
    await page
      .locator('.subject-switcher .subject-chip')
      .filter({ hasText: SUBJECT_LABEL_MAP.os })
      .first()
      .click()
    await page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' }).click()

    await page.locator('.q-cell').filter({ hasText: /^26\s*41$/ }).first().click()
    await expect(page.locator('.drawer.open')).toBeVisible()
    await expect(page.locator('.drawer .stem')).toContainText('旧题干：缓存中的题面')
    await page.locator('.drawer .close-btn').last().click()
    await expect(page.locator('.drawer.open')).toBeHidden()

    await page.unroute('**/api/v1/questions?*', staleQuestionsHandler)
    await page.route('**/api/v1/questions?*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(buildQuestionPayload('新题干：后台保存后的题面'))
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

    await page.locator('.q-cell').filter({ hasText: /^26\s*41$/ }).first().click()
    await expect(page.locator('.drawer .stem')).toContainText('新题干：后台保存后的题面')
  })
})
