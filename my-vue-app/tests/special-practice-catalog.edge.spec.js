import { expect, test } from '@playwright/test'
import { BACKEND_BASE_URL, fetchJson } from './helpers/userSession'

const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

async function openPracticeMatrix(page, subjectKey = 'ds') {
  await page.goto('/')
  await expect(page.locator('.special-layout')).toBeVisible()

  const subjectLabel = SUBJECT_LABEL_MAP[subjectKey]
  if (subjectLabel) {
    const subjectChip = page.locator('.subject-switcher .subject-chip').filter({ hasText: subjectLabel }).first()
    const isActive = (await subjectChip.getAttribute('class'))?.includes('active')
    if (!isActive) {
      await subjectChip.click()
    }
  }

  const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
  await practiceButton.click()
  await expect(practiceButton).toHaveClass(/active/)
}

async function getLatestYearQuestionPayload(request) {
  const yearsPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions/years`)
  const years = Array.isArray(yearsPayload?.years) ? yearsPayload.years.map((item) => Number(item)).filter((item) => item > 0) : []
  expect(years.length).toBeGreaterThan(0)

  const targetYear = years[0]
  const questionPayload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/questions?year=${targetYear}&limit=1000`)
  const items = Array.isArray(questionPayload?.items) ? questionPayload.items : []
  return {
    year: targetYear,
    payload: questionPayload,
    items
  }
}

function buildFallbackQuestionPayload(payload) {
  const cloned = JSON.parse(JSON.stringify(payload || {}))
  const items = Array.isArray(cloned?.items) ? cloned.items : []
  const dsItems = items.filter((item) => item?.subject === 'ds')

  expect(dsItems.length).toBeGreaterThanOrEqual(2)

  dsItems[0].pointIds = []
  dsItems[1].pointIds = ['OS-1-1']

  return {
    ...cloned,
    total: items.length,
    items
  }
}

async function findSubjectWithChapter(page, chapterName) {
  for (const [subjectKey, subjectLabel] of Object.entries(SUBJECT_LABEL_MAP)) {
    const subjectChip = page.locator('.subject-switcher .subject-chip').filter({ hasText: subjectLabel }).first()
    const isActive = (await subjectChip.getAttribute('class'))?.includes('active')
    if (!isActive) {
      await subjectChip.click()
    }
    const chapter = page.locator('.sidebar .chapter-node').filter({ hasText: chapterName }).first()
    if (await chapter.count()) {
      return { subjectKey, subjectLabel, chapter }
    }
  }
  return null
}

test.describe.serial('专项刷题目录交互 Edge 测试', () => {
  test('知识点讲解页会展示学习导引和知识脉络，而不是关联题目列表', async ({ page }) => {
    await page.goto('/')

    const firstChapter = page.locator('.sidebar .chapter-node').first()
    const firstToggle = firstChapter.locator('.chapter-toggle')
    const firstPointList = firstChapter.locator('.point-list')

    if (!(await firstPointList.isVisible().catch(() => false))) {
      await firstToggle.click()
    }

    await expect(firstPointList).toBeVisible()
    await firstPointList.locator('.point-item').first().click()

    const guidePanel = page.locator('.guide-panel')
    await expect(guidePanel).toBeVisible()
    await expect(guidePanel).toContainText('讲师导读')
    await expect(guidePanel).toContainText('知识脉络')
    await expect(guidePanel.locator('.guide-empty, .guide-content').first()).toBeVisible()
    await expect(guidePanel).not.toContainText('关联题目')
    await expect(guidePanel).not.toContainText('开始练这一组')
    await expect(guidePanel).not.toContainText('当前先展示系统导读')
    await expect(guidePanel.getByRole('button', { name: /当前知识点已学完，去刷题测试/ })).toBeVisible()
  })

  test('重复点击当前学科、切换章节和考点时会保留练题矩阵模式', async ({ page }) => {
    await openPracticeMatrix(page, 'ds')

    const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })
    const activeSubjectChip = page.locator('.subject-switcher .subject-chip.active').first()
    const firstChapter = page.locator('.sidebar .chapter-node').first()
    const firstPointList = firstChapter.locator('.point-list')
    const firstToggle = firstChapter.locator('.chapter-toggle')
    const workspaceContent = page.locator('.q-grid, .empty-tip').first()

    await expect(workspaceContent).toBeVisible()

    await activeSubjectChip.click()
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.guide-panel')).toHaveCount(0)
    await expect(workspaceContent).toBeVisible()

    await firstChapter.locator('.chapter-main').click()
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.guide-panel')).toHaveCount(0)
    await expect(workspaceContent).toBeVisible()

    if (!(await firstPointList.isVisible().catch(() => false))) {
      await firstToggle.click()
    }
    await expect(firstPointList).toBeVisible()
    await firstPointList.locator('.point-item').first().click()
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.guide-panel')).toHaveCount(0)
    await expect(workspaceContent).toBeVisible()
  })

  test('可以搜索章节考点、清空搜索并手动折叠章节', async ({ page }) => {
    await openPracticeMatrix(page, 'ds')

    const sidebar = page.locator('.sidebar').first()
    const searchInput = page.getByPlaceholder('搜索章节 / 考点 / 编码')
    const firstChapter = sidebar.locator('.chapter-node').first()
    const firstToggle = firstChapter.locator('.chapter-toggle')
    const firstPointList = firstChapter.locator('.point-list')

    await expect(firstPointList).not.toBeVisible()
    await expect(firstToggle).toContainText('▸')
    await firstToggle.click()
    await expect(firstToggle).toContainText('▾')
    await expect(firstPointList).toBeVisible()

    const pointCode = String((await firstPointList.locator('.point-code').first().textContent()) || '').trim()
    expect(pointCode).not.toBe('')

    await searchInput.fill(pointCode)
    await expect(sidebar.locator('.chapter-node').first()).toContainText(pointCode)
    await expect(firstPointList.locator('.point-code').first()).toHaveText(pointCode)
    await expect(page.getByRole('button', { name: '清空搜索' })).toBeVisible()

    await page.getByRole('button', { name: '清空搜索' }).click()
    await expect(searchInput).toHaveValue('')

    await firstToggle.click()
    await expect(firstToggle).toContainText('▸')
    await expect(firstPointList).not.toBeVisible()
  })

  test('跨学科关联题和待补知识点章节会进入专项目录并能正常出题', async ({ page, request }) => {
    const { year, payload } = await getLatestYearQuestionPayload(request)
    const fallbackPayload = buildFallbackQuestionPayload(payload)

    await page.route('**/api/v1/questions?*', async (route) => {
      const url = new URL(route.request().url())
      if (url.searchParams.get('year') === String(year)) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(fallbackPayload)
        })
        return
      }
      await route.continue()
    })

    await openPracticeMatrix(page, 'ds')
    const practiceButton = page.locator('.content-mode-switch').getByRole('button', { name: '练题矩阵' })

    const crossSubjectMeta = await findSubjectWithChapter(page, '跨学科关联题')
    expect(crossSubjectMeta).toBeTruthy()
    await crossSubjectMeta.chapter.locator('.chapter-main').click()
    await expect(page.locator('.matrix-head h3')).toContainText('跨学科关联题')
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.guide-panel')).toHaveCount(0)
    await expect(page.locator('.q-cell').first()).toBeVisible()

    const unassignedMeta = await findSubjectWithChapter(page, '待补知识点')
    expect(unassignedMeta).toBeTruthy()
    await unassignedMeta.chapter.locator('.chapter-main').click()
    await expect(page.locator('.matrix-head h3')).toContainText('待补知识点')
    await expect(practiceButton).toHaveClass(/active/)
    await expect(page.locator('.guide-panel')).toHaveCount(0)
    await expect(page.locator('.q-cell').first()).toBeVisible()
  })
})
