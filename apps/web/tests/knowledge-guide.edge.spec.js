import { expect, test } from '@playwright/test'
import { buildExamPath } from './helpers/userSession'

function guidePayload({ kind, subject = 'ds', title, summary, contentMarkdown, hasExactMatch = true }) {
  return {
    guide: {
      guideUid: `guide-e2e-${kind}`,
      kind,
      subject,
      chapterNumber: kind === 'subject' ? '' : '1',
      pointId: kind === 'point' ? 'DS-1-1' : '',
      title,
      summary,
      contentMarkdown
    },
    resolvedKind: kind,
    hasExactMatch
  }
}

test.describe.serial('知识点讲解 Edge 测试', () => {
  test('默认进入讲解，展示已发布正文，缺失精确 point 时回退章节并可切到练题矩阵', async ({ page }) => {
    await page.route('**/api/v1/guides/resolve**', async (route) => {
      const url = new URL(route.request().url())
      const pointId = url.searchParams.get('point_id') || ''
      const chapterId = url.searchParams.get('chapter_id') || ''

      if (pointId) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(
            guidePayload({
              kind: 'chapter',
              title: 'E2E 章节导读',
              summary: 'point 暂无精确讲解，回退到章节讲解。',
              contentMarkdown: '## E2E 章节正文\n\n这里是回退后的章节内容。',
              hasExactMatch: false
            })
          )
        })
        return
      }

      if (chapterId) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(
            guidePayload({
              kind: 'chapter',
              title: 'E2E 精确章节讲解',
              summary: '章节节点已有正式发布内容。',
              contentMarkdown: '## E2E 精确章节正文\n\n这里是章节节点正文。'
            })
          )
        })
        return
      }

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          guidePayload({
            kind: 'subject',
            title: 'E2E 学科导读',
            summary: '学科默认入口已发布。',
            contentMarkdown: '## E2E 学科正文\n\n默认进入讲解面板时应看到这段内容。'
          })
        )
      })
    })

    await page.goto(buildExamPath('/practice?subject=ds&mode=guide'))

    const guideButton = page.locator('.content-mode-switch').getByRole('button', { name: '知识点讲解' })
    await expect(guideButton).toHaveClass(/active/)
    await expect(page.locator('.guide-panel')).toContainText('E2E 学科导读')
    await expect(page.locator('.guide-panel')).toContainText('默认进入讲解面板时应看到这段内容')

    const firstChapter = page.locator('.chapter-node').first()
    await firstChapter.locator('.chapter-main').click()
    await expect(page.locator('.guide-panel')).toContainText('E2E 精确章节讲解')

    const firstPoint = firstChapter.locator('.point-item').first()
    await firstPoint.click()
    await expect(page.locator('.guide-panel')).toContainText('E2E 章节导读')
    await expect(page.locator('.guide-panel')).toContainText('已自动回退到章节导读')

    await page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' }).click()
    await expect(page.locator('.q-grid')).toBeVisible()
  })

  test('讲解加载失败时展示可理解的失败提示', async ({ page }) => {
    await page.route('**/api/v1/guides/resolve**', async (route) => {
      await route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '讲解服务临时不可用' })
      })
    })

    await page.goto(buildExamPath('/practice?subject=ds&mode=guide'))
    await expect(page.locator('.guide-panel')).toContainText('讲解内容加载失败')
    await expect(page.locator('.guide-panel')).toContainText('讲解服务临时不可用')
  })
})
