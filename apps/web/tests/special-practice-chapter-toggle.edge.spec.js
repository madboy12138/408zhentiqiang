import { expect, test } from '@playwright/test'
import { buildExamPath } from './helpers/userSession'

test('章节主体点击可展开折叠，搜索态保持展开', async ({ page }) => {
  await page.goto(buildExamPath('/practice'))
  await expect(page.locator('.special-layout')).toBeVisible()

  const chapterNode = page.locator('.chapter-node').first()
  const chapterRow = chapterNode.locator('.chapter-row')
  const chapterMain = chapterNode.locator('.chapter-main')
  const chapterToggle = chapterNode.locator('.chapter-toggle')
  const pointList = chapterNode.locator('.point-list')
  const firstPoint = chapterNode.locator('.point-item').first()

  await expect(chapterNode).toBeVisible()
  await expect(pointList).toBeHidden()

  await chapterMain.click()
  await expect(pointList).toBeVisible()
  await expect(chapterRow).toHaveClass(/active/)
  await expect.poll(() => new URL(page.url()).searchParams.get('chapter') || '').not.toBe('')

  await chapterMain.click()
  await expect(pointList).toBeHidden()

  await chapterToggle.click()
  await expect(pointList).toBeVisible()

  await firstPoint.click()
  await expect(pointList).toBeVisible()
  await expect(firstPoint).toHaveClass(/active/)

  await chapterMain.click()
  await expect(pointList).toBeVisible()
  await expect(chapterRow).toHaveClass(/active/)
  await expect(firstPoint).not.toHaveClass(/active/)

  await chapterMain.click()
  await expect(pointList).toBeHidden()

  const chapterName = ((await chapterNode.locator('.chapter-name').textContent()) || '').replace(/\s+/g, '')
  const searchTerm = chapterName.slice(0, Math.min(2, chapterName.length))
  expect(searchTerm.length).toBeGreaterThan(0)

  const searchInput = page.getByPlaceholder('搜索章节 / 考点 / 编码')
  await searchInput.fill(searchTerm)
  await expect(pointList).toBeVisible()

  await chapterMain.click()
  await expect(pointList).toBeVisible()

  await searchInput.fill('')
  await expect(pointList).toBeHidden()
})
