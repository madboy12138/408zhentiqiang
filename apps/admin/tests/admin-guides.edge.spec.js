import { expect, test } from '@playwright/test'

const LEARNING_BASE_URL = process.env.ADMIN_E2E_LEARNING_BASE_URL || 'http://127.0.0.1:5173'
const ADMIN_ACCOUNT = 'admin'
const ADMIN_PASSWORD = 'admin123456'
const E2E_EXAM_CODE = '408'
const PNG_BUFFER = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/a6QAAAAASUVORK5CYII=',
  'base64'
)

function resolveGuideChapterNumber(payload) {
  if (payload.kind === 'subject') {
    return ''
  }

  if (payload.chapterNumber) {
    return String(payload.chapterNumber)
  }

  if (payload.kind === 'point') {
    const match = String(payload.pointId || '').match(/^[^-]+-(\d+)-/)
    if (match?.[1]) {
      return match[1]
    }
  }

  return ''
}

function buildGuideMarkdown(payload) {
  const chapterNumber = resolveGuideChapterNumber(payload)
  const lines = [
    '---',
    `examCode: ${payload.examCode || E2E_EXAM_CODE}`,
    `kind: ${payload.kind}`,
    `section: ${payload.section}`
  ]

  if (chapterNumber) {
    lines.push(`chapterNumber: ${chapterNumber}`)
  }

  if (payload.pointId) {
    lines.push(`pointId: ${payload.pointId}`)
  }

  lines.push(`title: ${payload.title}`)

  if (payload.summary) {
    lines.push(`summary: ${payload.summary}`)
  }

  lines.push('---', '', payload.contentMarkdown)
  return lines.join('\n')
}

function buildTargetPath(payload) {
  const examCode = String(payload.examCode || E2E_EXAM_CODE)
  const section = String(payload.section || '')
  const chapterNumber = resolveGuideChapterNumber(payload)
  if (payload.kind === 'subject') {
    return `D:\\StudyProgram\\408zhentiqiang\\content\\guides\\${examCode}\\${section}\\index.md`
  }
  if (payload.kind === 'chapter') {
    return `D:\\StudyProgram\\408zhentiqiang\\content\\guides\\${examCode}\\${section}\\chapters\\${chapterNumber}.md`
  }
  return `D:\\StudyProgram\\408zhentiqiang\\content\\guides\\${examCode}\\${section}\\points\\${payload.pointId}.md`
}

function buildGuideResponse(payload, overrides = {}) {
  const chapterNumber = resolveGuideChapterNumber(payload)
  return {
    guide: {
      guideUid: overrides.guideUid || 'guide-admin-e2e',
      examCode: String(payload.examCode || E2E_EXAM_CODE),
      kind: String(payload.kind || ''),
      section: String(payload.section || ''),
      chapterNumber: chapterNumber,
      pointId: String(payload.pointId || ''),
      title: String(payload.title || ''),
      summary: String(payload.summary || ''),
      contentMarkdown: String(payload.contentMarkdown || '')
    },
    markdown: buildGuideMarkdown(payload),
    previewMode: 'server',
    targetPath: buildTargetPath(payload),
    ...overrides
  }
}

function createGuideSourceSummary(overrides = {}) {
  return {
    hasMarkdown: true,
    hasDatabase: false,
    loadedFrom: 'markdown',
    syncStatus: 'markdown-only',
    ...overrides
  }
}

function buildGuideLoadQuery(requestUrl) {
  const url = new URL(requestUrl)
  return {
    examCode: url.searchParams.get('exam_code') || '',
    kind: url.searchParams.get('kind') || '',
    section: url.searchParams.get('section') || '',
    chapterNumber: url.searchParams.get('chapter_number') || '',
    pointId: url.searchParams.get('point_id') || ''
  }
}

async function setupGuideWorkspaceRoutes(page, { capturedActions = [], persistedGuideState }) {
  await page.route('**/api/v1/admin/guides/preview', async (route) => {
    const payload = JSON.parse(route.request().postData() || '{}')
    capturedActions.push({ action: 'preview', payload })
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        message: '预览已生成，可继续检查内容。',
        ...buildGuideResponse(payload)
      })
    })
  })

  await page.route('**/api/v1/admin/guides/save-markdown', async (route) => {
    const payload = JSON.parse(route.request().postData() || '{}')
    capturedActions.push({ action: 'save', payload })
    persistedGuideState.current = buildGuideResponse(payload, {
      savedPath: buildTargetPath(payload),
      sourceSummary: createGuideSourceSummary()
    })
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        message: '讲解源文件已保存到 guides 目录。',
        ...persistedGuideState.current
      })
    })
  })

  await page.route('**/api/v1/admin/guides/publish', async (route) => {
    const payload = JSON.parse(route.request().postData() || '{}')
    capturedActions.push({ action: 'publish', payload })
    persistedGuideState.current = buildGuideResponse(payload, {
      savedPath: buildTargetPath(payload),
      publishAction: 'created',
      sourceSummary: createGuideSourceSummary({
        hasDatabase: true,
        syncStatus: 'synced'
      })
    })
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        message: '讲解已保存并发布。',
        ...persistedGuideState.current
      })
    })
  })

  await page.route('**/api/v1/admin/guides/load?*', async (route) => {
    capturedActions.push({
      action: 'load',
      query: buildGuideLoadQuery(route.request().url())
    })

    if (!persistedGuideState.current) {
      await route.fulfill({
        status: 404,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '未找到对应讲解，请先录入后再读取。' })
      })
      return
    }

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        message: '讲解已载入，可继续编辑。',
        ...persistedGuideState.current
      })
    })
  })

  await page.route('**/api/v1/admin/guides/upload-image', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        message: '配图已上传并插入正文。',
        markdown: '![配图1](/guide-assets/408/os/chapter/chapter-2/guide-diagram.png)'
      })
    })
  })
}

async function selectGuideTarget(page, payload) {
  const targetNodeSection = page.locator('.section').filter({ hasText: '目标节点' }).first()
  const getSelect = (labelText) => targetNodeSection.locator(`label:has(span:text-is("${labelText}"))`).locator('select')

  await getSelect('考试').selectOption(payload.examCode || E2E_EXAM_CODE)
  await getSelect('层级').selectOption(payload.kind)
  await getSelect('分册').selectOption(payload.section)

  if (payload.kind === 'chapter' || payload.kind === 'point') {
    await getSelect('章节').selectOption(resolveGuideChapterNumber(payload))
  }

  if (payload.kind === 'point') {
    await getSelect('考点').selectOption(String(payload.pointId || ''))
  }

  return targetNodeSection
}

async function fillGuideWorkspace(page, payload) {
  await selectGuideTarget(page, payload)
  await page.getByPlaceholder('例如：算法复杂度分析 / 进程管理导读').fill(payload.title)
  await page.getByPlaceholder('用于讲解页顶部导语、列表摘要和工作台快速识别。').fill(payload.summary)
  await page.getByPlaceholder('请直接输入教辅式 Markdown 长文。').fill(payload.contentMarkdown)
}

async function loginAdminUi(page) {
  await page.goto('/admin/login')
  await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()

  const loginForm = page.locator('.login-form')
  await loginForm.locator('input').nth(0).fill(ADMIN_ACCOUNT)
  await loginForm.locator('input').nth(1).fill(ADMIN_PASSWORD)
  await loginForm.getByRole('button', { name: '进入管理台' }).click()

  await expect(page.locator('.workspace-nav')).toBeVisible()
}

async function openGuideWorkspace(page) {
  await loginAdminUi(page)
  await page.getByRole('button', { name: '讲解工作台' }).click()
  await expect(page.getByRole('button', { name: '讲解工作台' })).toHaveClass(/active/)
  await expect(page.getByRole('heading', { name: '录入知识点讲解' })).toBeVisible()
  await page.locator('.section').filter({ hasText: '目标节点' }).first().locator('label:has(span:text-is("考试"))').locator('select').selectOption(E2E_EXAM_CODE)
}

test.describe('讲解工作台 Edge 测试', () => {
  test('管理员可以在讲解工作台预览保存发布并回填已有讲解', async ({ page }) => {
    const capturedActions = []
    const persistedGuideState = { current: null }

    await page.setViewportSize({ width: 1920, height: 1080 })
    await setupGuideWorkspaceRoutes(page, { capturedActions, persistedGuideState })

    await openGuideWorkspace(page)

    const pageBox = await page.locator('.page').boundingBox()
    expect(pageBox).toBeTruthy()
    expect(pageBox?.width || 0).toBeGreaterThan(1680)
    expect(pageBox?.x || 0).toBeGreaterThan(40)

    await selectGuideTarget(page, {
      examCode: E2E_EXAM_CODE,
      kind: 'chapter',
      section: 'os',
      chapterNumber: '2'
    })

    const titleInput = page.getByPlaceholder('例如：算法复杂度分析 / 进程管理导读')
    const summaryInput = page.getByPlaceholder('用于讲解页顶部导语、列表摘要和工作台快速识别。')
    const contentTextarea = page.getByPlaceholder('请直接输入教辅式 Markdown 长文。')

    await titleInput.fill('进程、线程与处理机调度 [讲解工作台 E2E]')
    await summaryInput.fill('测试章节导读的工作台预览、保存、发布与回填链路。')
    await contentTextarea.fill(
      ['## 本章导读', '', '进程管理不是三个孤立小节，而是“进程如何存在、如何协作、如何被调度”的连续展开。'].join(
        '\n'
      )
    )

    await contentTextarea.click()
    await contentTextarea.press('End')
    await page.locator('input[type="file"]').setInputFiles({
      name: 'guide-diagram.png',
      mimeType: 'image/png',
      buffer: PNG_BUFFER
    })

    await expect(page.locator('.feedback.success')).toContainText('配图已上传并插入正文。')
    await expect(contentTextarea).toHaveValue(/!\[配图1\]\(\/guide-assets\/408\/os\/chapter\/chapter-2\/guide-diagram\.png\)/)

    const previewResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/preview')
    )
    await page.getByRole('button', { name: '生成预览' }).click()
    const previewResponse = await previewResponsePromise
    expect(previewResponse.ok()).toBeTruthy()

    await expect(page.getByText('预览已生成，可继续检查内容。')).toBeVisible()
    await expect(page.locator('.preview-card')).toContainText('进程、线程与处理机调度 [讲解工作台 E2E]')
    await expect(page.locator('.guide-preview')).toContainText('本章导读')

    const saveResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/save-markdown')
    )
    await page.getByRole('button', { name: '保存源文件' }).click()
    const saveResponse = await saveResponsePromise
    expect(saveResponse.ok()).toBeTruthy()

    await expect(page.getByText('讲解源文件已保存到 guides 目录。')).toBeVisible()
    await expect(page.locator('.preview-card')).toContainText('已找到源文件')
    await expect(page.locator('.preview-card')).toContainText('仅保存了源文件')

    const publishResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/publish')
    )
    await page.getByRole('button', { name: '发布讲解' }).click()
    const publishResponse = await publishResponsePromise
    expect(publishResponse.ok()).toBeTruthy()

    await expect(page.getByText('讲解已保存并发布。')).toBeVisible()
    await expect(page.locator('.preview-card')).toContainText('已发布')
    await expect(page.locator('.preview-card')).toContainText('源文件与已发布内容一致')

    await titleInput.fill('临时改动，不应覆盖已发布讲解')
    await summaryInput.fill('临时摘要')
    await contentTextarea.fill('# 临时草稿\n\n这段内容会在读取已有后被回填覆盖。')
    await expect(page.getByText('内容已更新，右侧预览尚未刷新，请重新生成预览。')).toBeVisible()

    const loadResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'GET' && response.url().includes('/api/v1/admin/guides/load?')
    )
    await page.getByRole('button', { name: '读取已有' }).click()
    const loadResponse = await loadResponsePromise
    expect(loadResponse.ok()).toBeTruthy()

    await expect(page.getByText('讲解已载入，可继续编辑。')).toBeVisible()
    await expect(titleInput).toHaveValue('进程、线程与处理机调度 [讲解工作台 E2E]')
    await expect(summaryInput).toHaveValue('测试章节导读的工作台预览、保存、发布与回填链路。')
    await expect(contentTextarea).toHaveValue(/## 本章导读/)

    expect(capturedActions).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          action: 'preview',
          payload: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'chapter',
            section: 'os',
            chapterNumber: '2',
            pointId: '',
            title: '进程、线程与处理机调度 [讲解工作台 E2E]'
          })
        }),
        expect.objectContaining({
          action: 'save',
          payload: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'chapter',
            section: 'os',
            chapterNumber: '2'
          })
        }),
        expect.objectContaining({
          action: 'publish',
          payload: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'chapter',
            section: 'os',
            chapterNumber: '2'
          })
        }),
        expect.objectContaining({
          action: 'load',
          query: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'chapter',
            section: 'os',
            chapterNumber: '2',
            pointId: ''
          })
        })
      ])
    )
  })

  test('讲解工作台支持学科总览讲解的预览保存与回填', async ({ page }) => {
    const capturedActions = []
    const persistedGuideState = { current: null }
    const payload = {
      examCode: E2E_EXAM_CODE,
      kind: 'subject',
      section: 'cn',
      chapterNumber: '',
      pointId: '',
      title: '计算机网络总览 [讲解工作台 E2E]',
      summary: '面向学科总览的导读与回填测试。',
      contentMarkdown: '## 学科总览\n\n先理解分层与协议，再回到题型。'
    }

    await setupGuideWorkspaceRoutes(page, { capturedActions, persistedGuideState })
    await openGuideWorkspace(page)
    const targetNodeSection = await selectGuideTarget(page, payload)

    await expect(targetNodeSection.locator('select')).toHaveCount(3)

    await fillGuideWorkspace(page, payload)

    const previewResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/preview')
    )
    await page.getByRole('button', { name: '生成预览' }).click()
    const previewResponse = await previewResponsePromise
    expect(previewResponse.ok()).toBeTruthy()

    await expect(page.locator('.preview-card')).toContainText(buildTargetPath(payload))
    await expect(page.locator('.guide-preview')).toContainText('学科总览')

    const saveResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/save-markdown')
    )
    await page.getByRole('button', { name: '保存源文件' }).click()
    const saveResponse = await saveResponsePromise
    expect(saveResponse.ok()).toBeTruthy()

    await page.getByPlaceholder('例如：算法复杂度分析 / 进程管理导读').fill('临时学科草稿')
    await page.getByPlaceholder('用于讲解页顶部导语、列表摘要和工作台快速识别。').fill('临时摘要')
    await page.getByPlaceholder('请直接输入教辅式 Markdown 长文。').fill('# 临时内容')

    const loadResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'GET' && response.url().includes('/api/v1/admin/guides/load?')
    )
    await page.getByRole('button', { name: '读取已有' }).click()
    const loadResponse = await loadResponsePromise
    expect(loadResponse.ok()).toBeTruthy()

    await expect(page.getByPlaceholder('例如：算法复杂度分析 / 进程管理导读')).toHaveValue(payload.title)
    await expect(page.getByPlaceholder('用于讲解页顶部导语、列表摘要和工作台快速识别。')).toHaveValue(payload.summary)
    await expect(page.getByPlaceholder('请直接输入教辅式 Markdown 长文。')).toHaveValue(payload.contentMarkdown)

    expect(capturedActions).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          action: 'preview',
          payload: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'subject',
            section: 'cn',
            chapterNumber: '',
            pointId: '',
            title: payload.title
          })
        }),
        expect.objectContaining({
          action: 'save',
          payload: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'subject',
            section: 'cn',
            chapterNumber: '',
            pointId: ''
          })
        }),
        expect.objectContaining({
          action: 'load',
          query: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'subject',
            section: 'cn',
            chapterNumber: '',
            pointId: ''
          })
        })
      ])
    )
  })

  test('讲解工作台支持考点讲解的预览保存与回填', async ({ page }) => {
    const capturedActions = []
    const persistedGuideState = { current: null }
    const payload = {
      examCode: E2E_EXAM_CODE,
      kind: 'point',
      section: 'ds',
      chapterNumber: '1',
      pointId: 'DS-1-1',
      title: '数据结构考点讲解 [讲解工作台 E2E]',
      summary: '面向考点讲解的导读与回填测试。',
      contentMarkdown: '## 考点拆解\n\n先抓定义，再抓典型操作。'
    }

    await setupGuideWorkspaceRoutes(page, { capturedActions, persistedGuideState })
    await openGuideWorkspace(page)
    await fillGuideWorkspace(page, payload)

    const previewResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/preview')
    )
    await page.getByRole('button', { name: '生成预览' }).click()
    const previewResponse = await previewResponsePromise
    expect(previewResponse.ok()).toBeTruthy()

    await expect(page.locator('.preview-card')).toContainText(buildTargetPath(payload))
    await expect(page.locator('.guide-preview')).toContainText('考点拆解')

    const saveResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/save-markdown')
    )
    await page.getByRole('button', { name: '保存源文件' }).click()
    const saveResponse = await saveResponsePromise
    expect(saveResponse.ok()).toBeTruthy()

    await page.getByPlaceholder('例如：算法复杂度分析 / 进程管理导读').fill('临时考点草稿')
    await page.getByPlaceholder('用于讲解页顶部导语、列表摘要和工作台快速识别。').fill('临时摘要')
    await page.getByPlaceholder('请直接输入教辅式 Markdown 长文。').fill('# 临时内容')

    const loadResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'GET' && response.url().includes('/api/v1/admin/guides/load?')
    )
    await page.getByRole('button', { name: '读取已有' }).click()
    const loadResponse = await loadResponsePromise
    expect(loadResponse.ok()).toBeTruthy()

    await expect(page.getByPlaceholder('例如：算法复杂度分析 / 进程管理导读')).toHaveValue(payload.title)
    await expect(page.getByPlaceholder('用于讲解页顶部导语、列表摘要和工作台快速识别。')).toHaveValue(payload.summary)
    await expect(page.getByPlaceholder('请直接输入教辅式 Markdown 长文。')).toHaveValue(payload.contentMarkdown)
    await expect(page.locator('.preview-card')).toContainText(buildTargetPath(payload))

    expect(capturedActions).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          action: 'preview',
          payload: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'point',
            section: 'ds',
            chapterNumber: '',
            pointId: 'DS-1-1',
            title: payload.title
          })
        }),
        expect.objectContaining({
          action: 'save',
          payload: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'point',
            section: 'ds',
            chapterNumber: '',
            pointId: 'DS-1-1'
          })
        }),
        expect.objectContaining({
          action: 'load',
          query: expect.objectContaining({
            examCode: E2E_EXAM_CODE,
            kind: 'point',
            section: 'ds',
            chapterNumber: '',
            pointId: 'DS-1-1'
          })
        })
      ])
    )
  })

  test('管理员发布章节讲解后，学习端考点节点能看到真实回退内容', async ({ page }) => {
    const stamp = Date.now()
    const payload = {
      examCode: E2E_EXAM_CODE,
      kind: 'chapter',
      section: 'ds',
      chapterNumber: '1',
      pointId: '',
      title: `E2E 跨端章节讲解 ${stamp}`,
      summary: '学习端点选考点时应回退到这份章节讲解。',
      contentMarkdown: `## 跨端发布章节正文\n\n这段内容来自讲解工作台真实发布链路 ${stamp}。`
    }

    await openGuideWorkspace(page)
    await fillGuideWorkspace(page, payload)

    const publishResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/publish')
    )
    await page.getByRole('button', { name: '发布讲解' }).click()
    const publishResponse = await publishResponsePromise
    expect(publishResponse.ok()).toBeTruthy()

    await expect(page.getByText('讲解已保存并发布。')).toBeVisible()

    await page.goto(`${LEARNING_BASE_URL}/practice?exam=${E2E_EXAM_CODE}&subject=ds&chapter=ds-chapter-1&point=DS-1-1&mode=guide`)
    await expect(page.locator('.guide-panel')).toContainText(payload.title)
    await expect(page.locator('.guide-panel')).toContainText('已自动回退到章节导读')
    await expect(page.locator('.guide-panel')).toContainText('这段内容来自讲解工作台真实发布链路')
  })

  test('讲解工作台请求返回 401 时会清空会话并退回登录页', async ({ page }) => {
    await openGuideWorkspace(page)

    await page.route('**/api/v1/admin/guides/preview', async (route) => {
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '登录已过期，请重新进入管理台' })
      })
    })

    const expiredResponsePromise = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/guides/preview')
    )
    await page.getByRole('button', { name: '生成预览' }).click()
    const expiredResponse = await expiredResponsePromise

    expect(expiredResponse.status()).toBe(401)
    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()
    await expect(page).toHaveURL(/\/admin\/login$/)
    await expect(page.locator('.feedback.error')).toContainText('登录已过期，请重新进入管理台')
    await expect(page.locator('.workspace-nav')).toHaveCount(0)
    await expect
      .poll(() => page.evaluate(() => sessionStorage.getItem('admin.auth.session.v1')))
      .toBeNull()
  })

  test('讲解发布失败时不会把仅保存的草稿误显示为已发布', async ({ page }) => {
    let persistedGuide = null

    await page.route('**/api/v1/admin/guides/save-markdown', async (route) => {
      const payload = JSON.parse(route.request().postData() || '{}')
      persistedGuide = buildGuideResponse(payload, {
        savedPath: buildTargetPath(payload),
        sourceSummary: {
          hasMarkdown: true,
          hasDatabase: false,
          loadedFrom: 'markdown',
          syncStatus: 'markdown-only'
        }
      })
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          message: '讲解源文件已保存到 guides 目录。',
          ...persistedGuide
        })
      })
    })

    await page.route('**/api/v1/admin/guides/publish', async (route) => {
      await route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '发布讲解失败，请稍后重试' })
      })
    })

    await page.route('**/api/v1/admin/guides/load?*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          message: '讲解已载入，可继续编辑。',
          ...persistedGuide
        })
      })
    })

    await openGuideWorkspace(page)

    await selectGuideTarget(page, {
      examCode: E2E_EXAM_CODE,
      kind: 'chapter',
      section: 'os',
      chapterNumber: '2'
    })

    await page.getByPlaceholder('例如：算法复杂度分析 / 进程管理导读').fill('失败态讲解')
    await page.getByPlaceholder('用于讲解页顶部导语、列表摘要和工作台快速识别。').fill('只保存，不应被标成已发布')
    await page.getByPlaceholder('请直接输入教辅式 Markdown 长文。').fill('## 临时正文\n\n等待发布。')

    await page.getByRole('button', { name: '保存源文件' }).click()
    await expect(page.locator('.preview-card')).toContainText('仅保存了源文件')

    await page.getByRole('button', { name: '发布讲解' }).click()
    await expect(page.locator('.feedback.error')).toContainText('发布讲解失败，请稍后重试')
    await expect(page.locator('.preview-card')).toContainText('仅保存了源文件')
    await expect(page.locator('.preview-card')).not.toContainText('源文件与已发布内容一致')

    await page.getByRole('button', { name: '读取已有' }).click()
    await expect(page.locator('.preview-card')).toContainText('仅保存了源文件')
    await expect(page.locator('.preview-card')).not.toContainText('源文件与已发布内容一致')
  })
})
