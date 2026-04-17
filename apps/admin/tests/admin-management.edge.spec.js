import { expect, test } from '@playwright/test'
import { BACKEND_BASE_URL } from './helpers/backendRuntime.js'

const LEARNING_BASE_URL = process.env.ADMIN_E2E_LEARNING_BASE_URL || 'http://127.0.0.1:5173'
const ADMIN_ACCOUNT = 'admin'
const ADMIN_PASSWORD = 'admin123456'
const E2E_EXAM_CODE = '408'
const SUBJECT_LABEL_MAP = {
  ds: '数据结构',
  co: '计算机组成原理',
  os: '操作系统',
  cn: '计算机网络'
}

function relationCountTotal(summary) {
  return Number(summary?.commentCount || 0) + Number(summary?.tagCount || 0) + Number(summary?.wrongBookCount || 0) + Number(summary?.submissionCount || 0)
}

function createRunStamp() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
}

function buildQuestionPayload(question) {
  return {
    questionUid: String(question?.questionUid || ''),
    examCode: String(question?.examCode || E2E_EXAM_CODE),
    year: Number(question?.year || 0),
    questionId: Number(question?.questionId || 0),
    answerType: String(question?.answerType || (String(question?.type || '').trim() === 'choice' ? 'single_choice' : 'structured_text')),
    questionType: String(question?.questionType || String(question?.type || 'choice')),
    section: String(question?.section || question?.subject || 'ds'),
    score: Number(question?.score || 2),
    title: String(question?.title || ''),
    pointIds: Array.isArray(question?.pointIds) ? question.pointIds.map((item) => String(item || '')) : [],
    options: Array.isArray(question?.options)
      ? question.options.map((item) => ({
          key: String(item?.key || ''),
          text: String(item?.text || '')
        }))
      : [],
    answer: String(question?.answer || ''),
    stem: String(question?.stem || ''),
    analysis: String(question?.analysis || ''),
    subQuestions: Array.isArray(question?.subQuestions)
      ? question.subQuestions.map((item, index) => ({
          id: Number(item?.id || index + 1),
          stem: String(item?.stem || ''),
          answer: String(item?.answer || '')
        }))
      : [],
    gradingRubric: question?.gradingRubric && typeof question.gradingRubric === 'object' ? question.gradingRubric : {},
    gradingRubricDraft: question?.gradingRubricDraft && typeof question.gradingRubricDraft === 'object' ? question.gradingRubricDraft : {}
  }
}

async function fetchJson(request, url, options = {}) {
  const response = await request.fetch(url, options)
  expect(response.ok()).toBeTruthy()
  return await response.json()
}

async function loginAdminApi(request) {
  const payload = await fetchJson(request, `${BACKEND_BASE_URL}/api/v1/admin/auth/login`, {
    method: 'POST',
    data: JSON.stringify({
      account: ADMIN_ACCOUNT,
      password: ADMIN_PASSWORD
    }),
    headers: {
      'Content-Type': 'application/json'
    }
  })

  expect(payload?.accessToken).toBeTruthy()
  return String(payload.accessToken)
}

async function fetchAdminJson(request, accessToken, path, options = {}) {
  return await fetchJson(request, `${BACKEND_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${accessToken}`
    }
  })
}

async function searchAuthoringQuestionsApi(request, accessToken, query = {}) {
  const search = new URLSearchParams()
  Object.entries(query).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value) !== '') {
      search.set(key, String(value))
    }
  })
  if (!search.has('examCode')) search.set('examCode', E2E_EXAM_CODE)
  if (!search.has('limit')) search.set('limit', '40')
  return await fetchAdminJson(request, accessToken, `/api/v1/admin/authoring/search?${search.toString()}`)
}

async function loadAuthoringQuestionApi(request, accessToken, questionUid) {
  return await fetchAdminJson(request, accessToken, `/api/v1/admin/authoring/${encodeURIComponent(questionUid)}`)
}

async function publishAuthoringDraftApi(request, accessToken, payload) {
  return await fetchAdminJson(request, accessToken, '/api/v1/admin/authoring/publish', {
    method: 'POST',
    data: JSON.stringify({
      ...payload,
      overwrite: true
    }),
    headers: {
      'Content-Type': 'application/json'
    }
  })
}

async function getAdminQuestionFixture(request, accessToken) {
  const listPayload = await searchAuthoringQuestionsApi(request, accessToken)
  const items = Array.isArray(listPayload?.items) ? listPayload.items : []
  const target =
    items.find((item) => item?.questionUid && item?.title && relationCountTotal(item?.relationSummary) > 0) ||
    items.find((item) => item?.questionUid && item?.title)
  expect(target).toBeTruthy()

  const detailPayload = await loadAuthoringQuestionApi(request, accessToken, target.questionUid)

  return {
    summary: target,
    detail: detailPayload
  }
}

async function waitForAuthoringDraftTitle(request, accessToken, questionUid, expectedTitle) {
  await expect
    .poll(
      async () => {
        const draft = await loadAuthoringQuestionApi(request, accessToken, questionUid)
        return String(draft?.question?.title || '')
      },
      {
        message: '等待录题工作台草稿标题与发布结果一致',
        timeout: 10000
      }
    )
    .toBe(expectedTitle)

  return await loadAuthoringQuestionApi(request, accessToken, questionUid)
}

async function loginAdminUi(page) {
  await page.goto('/admin/login')
  await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()

  const loginForm = page.locator('.login-form')
  await loginForm.locator('input').nth(0).fill(ADMIN_ACCOUNT)
  await loginForm.locator('input').nth(1).fill(ADMIN_PASSWORD)
  await loginForm.getByRole('button', { name: /^(登录|进入管理台)$/ }).click()

  await expect(page.locator('.workspace-nav')).toBeVisible()
  await expect(page.getByRole('button', { name: '录题工作台' })).toHaveClass(/active/)
  const searchPanel = page.getByRole('article', { name: '题目检索面板' })
  await searchPanel.locator('label:has(span:text-is("考试"))').locator('select').selectOption(E2E_EXAM_CODE)
}

async function getAdminAccessToken(page) {
  return await page.evaluate(() => {
    const raw = sessionStorage.getItem('admin.auth.session.v1')
    if (!raw) return ''
    const parsed = JSON.parse(raw)
    return parsed?.accessToken || ''
  })
}

async function loadAuthoringQuestionInUi(page, question) {
  const keyword = String(question?.title || '').slice(0, Math.min(String(question?.title || '').length, 8))
  const searchPanel = page.getByRole('article', { name: '题目检索面板' })
  const getSearchPanelSelect = (labelText) => searchPanel.locator(`label:has(span:text-is("${labelText}"))`).locator('select')
  const targetSection = String(question.section || question.subject || 'ds')
  const searchResponsePromise = page.waitForResponse(
    (response) => response.request().method() === 'GET' && response.url().includes('/api/v1/admin/authoring/search?')
  )

  await getSearchPanelSelect('考试').selectOption(String(question?.examCode || E2E_EXAM_CODE))
  await searchPanel.getByLabel('年份').fill(String(question.year))
  const availableSections = await getSearchPanelSelect('分册').locator('option').evaluateAll((options) => options.map((option) => option.value))
  if (availableSections.includes(targetSection)) {
    await getSearchPanelSelect('分册').selectOption(targetSection)
  }
  await searchPanel.getByLabel('关键词').fill(keyword)
  await searchPanel.getByRole('button', { name: '查询题目' }).click()
  await searchResponsePromise

  const questionCard = page
    .locator('.result-card')
    .filter({ hasText: `第 ${question.questionId} 题` })
    .filter({ hasText: String(question?.title || '') })
    .first()
  await expect(questionCard).toBeVisible()

  const detailResponsePromise = page.waitForResponse(
    (response) =>
      response.request().method() === 'GET' &&
      response.url().includes(`/api/v1/admin/authoring/${encodeURIComponent(question.questionUid)}`)
  )
  await questionCard.click()
  await detailResponsePromise

  await expect(page.locator('.result-card.active')).toContainText(`第 ${question.questionId} 题`)
  await expect(page.locator('.result-card.active')).toContainText(String(question?.title || ''))
  return questionCard
}

async function refreshAuthoringPreview(page) {
  const previewActionButton = page.locator('.preview-card').getByRole('button', { name: /^(刷新预览|生成预览)$/ })
  await expect(previewActionButton).toBeVisible()

  const previewResponsePromise = page.waitForResponse(
    (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/preview')
  )
  await previewActionButton.click()
  return await previewResponsePromise
}

test.describe.serial('后台管理 Edge 测试', () => {
  test('未登录访问后台受保护页会跳转到登录页，登录后回到原目标页', async ({ page }) => {
    await page.goto('/admin/authoring')
    await expect(page).toHaveURL(/\/admin\/login$/)
    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()

    const loginForm = page.locator('.login-form')
    await loginForm.locator('input').nth(0).fill(ADMIN_ACCOUNT)
    await loginForm.locator('input').nth(1).fill(ADMIN_PASSWORD)
    await loginForm.getByRole('button', { name: /^(登录|进入管理台)$/ }).click()

    await expect(page).toHaveURL(/\/admin\/authoring$/)
    await expect(page.getByRole('button', { name: '录题工作台' })).toHaveClass(/active/)
  })

  test('已登录访问不存在的管理端地址会显示 404 并可回到录题工作台', async ({ page }) => {
    await loginAdminUi(page)

    await page.goto('/admin/does-not-exist')
    await expect(page.locator('.workspace-nav')).toBeVisible()
    await expect(page.locator('.not-found-card')).toBeVisible()
    await expect(page.getByRole('heading', { name: '管理端地址不存在' })).toBeVisible()

    await page.getByRole('link', { name: '返回录题工作台' }).click()
    await expect(page).toHaveURL(/\/admin\/authoring$/)
    await expect(page.getByRole('button', { name: '录题工作台' })).toHaveClass(/active/)
  })

  test('录题页在未选择搜索考试时仍可先在编辑区选择考试', async ({ page }) => {
    await page.goto('/admin/login')
    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()

    const loginForm = page.locator('.login-form')
    await loginForm.locator('input').nth(0).fill(ADMIN_ACCOUNT)
    await loginForm.locator('input').nth(1).fill(ADMIN_PASSWORD)
    await loginForm.getByRole('button', { name: /^(登录|进入管理台)$/ }).click()

    await expect(page).toHaveURL(/\/admin\/authoring$/)

    const searchPanel = page.getByRole('article', { name: '题目检索面板' })
    const editorShell = page.locator('.editor-shell')
    const searchExamSelect = searchPanel.locator('label:has(span:text-is("考试"))').locator('select')
    const editorExamSelect = editorShell.locator('label:has(span:text-is("考试"))').locator('select')
    const yearInput = editorShell.locator('label').filter({ hasText: '年份' }).locator('input[type="number"]')
    const basicInfoSection = editorShell.locator('.section.surface').filter({ hasText: '基本信息' }).first()
    const editorContent = editorShell.locator('.editor-content')

    await expect(searchExamSelect).toHaveValue('')
    await expect(editorExamSelect).toHaveValue('')
    await expect(editorExamSelect).toBeEnabled()
    await expect(yearInput).toBeDisabled()

    const basicInfoBox = await basicInfoSection.boundingBox()
    const editorContentBox = await editorContent.boundingBox()
    const editorContentMetrics = await editorContent.evaluate((node) => ({
      clientHeight: node.clientHeight,
      scrollHeight: node.scrollHeight,
      overflowY: getComputedStyle(node).overflowY
    }))
    expect(basicInfoBox).toBeTruthy()
    expect(editorContentBox).toBeTruthy()
    expect((basicInfoBox?.y || 0)).toBeGreaterThanOrEqual((editorContentBox?.y || 0) - 1)
    expect(editorContentMetrics.clientHeight).toBeGreaterThan(0)
    expect(editorContentMetrics.scrollHeight).toBeGreaterThanOrEqual(editorContentMetrics.clientHeight)
    expect(['auto', 'scroll']).toContain(editorContentMetrics.overflowY)

    await editorExamSelect.selectOption('396')

    await expect(page).toHaveURL(/\/admin\/authoring\?exam=396$/)
    await expect(searchExamSelect).toHaveValue('396')
    await expect(editorExamSelect).toHaveValue('396')
    await expect(yearInput).toBeEnabled()
  })

  test('空白录题面板的题干输入框初始更紧凑，录入后和专注模式会变高', async ({ page }) => {
    await page.goto('/admin/login')
    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()

    const loginForm = page.locator('.login-form')
    await loginForm.locator('input').nth(0).fill(ADMIN_ACCOUNT)
    await loginForm.locator('input').nth(1).fill(ADMIN_PASSWORD)
    await loginForm.getByRole('button', { name: /^(登录|进入管理台)$/ }).click()

    await expect(page).toHaveURL(/\/admin\/authoring$/)

    const searchPanel = page.getByRole('article', { name: '题目检索面板' })
    const editorShell = page.locator('.editor-shell')
    const editorExamSelect = editorShell.locator('label:has(span:text-is("考试"))').locator('select')
    await editorExamSelect.evaluate((node, value) => {
      node.value = value
      node.dispatchEvent(new Event('change', { bubbles: true }))
    }, '396')
    await expect(page).toHaveURL(/\/admin\/authoring\?exam=396$/)
    await page.getByRole('button', { name: '新建题目' }).click()

    const stemInput = page.getByPlaceholder('请输入题干')
    const focusStemButton = editorShell.getByRole('button', { name: '专注编辑题干' })

    const blankStemHeight = (await stemInput.boundingBox())?.height || 0

    expect(blankStemHeight).toBeGreaterThan(0)
    expect(blankStemHeight).toBeLessThanOrEqual(280)

    const longStem = `空白态高度检查\n\n${'录题工作台空白态会先收紧。'.repeat(80)}`
    await stemInput.evaluate((node, value) => {
      node.value = value
      node.dispatchEvent(new Event('input', { bubbles: true }))
    }, longStem)

    await expect
      .poll(async () => (await stemInput.boundingBox())?.height || 0)
      .toBeGreaterThan(blankStemHeight + 60)

    const filledStemHeight = (await stemInput.boundingBox())?.height || 0
    await focusStemButton.evaluate((node) => {
      node.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    })

    await expect(searchPanel).toBeHidden()
    await expect(page.locator('.preview-column')).toBeHidden()
    await expect
      .poll(async () => (await stemInput.boundingBox())?.height || 0)
      .toBeGreaterThan(filledStemHeight + 60)
  })

  test('管理员可以在统一录题工作台搜索并编辑已有题目', async ({ page, request }) => {
    test.slow()

    const runStamp = createRunStamp()
    const adminToken = await loginAdminApi(request)
    const fixture = await getAdminQuestionFixture(request, adminToken)
    const originalQuestion = fixture.detail.question
    const originalPayload = buildQuestionPayload(originalQuestion)
    const originalTitle = String(originalQuestion?.title || '')
    const updatedTitle = `${originalTitle} [录题统一页 ${runStamp}]`
    let testError = null

    try {
      await loginAdminUi(page)
      const publishButton = page.getByRole('button', { name: '发布到题库' })

      await expect(publishButton).toBeDisabled()
      await page.evaluate(() => window.scrollTo(0, 400))
      await expect.poll(() => page.evaluate(() => window.scrollY)).toBeLessThan(220)

      const questionCard = await loadAuthoringQuestionInUi(page, originalQuestion)

      const workspaceColumns = await page.locator('.workspace').evaluate((node) => getComputedStyle(node).gridTemplateColumns.split(' ').filter(Boolean))
      expect(workspaceColumns).toHaveLength(3)
      const workspaceWidths = await page.locator('.workspace').evaluate(() => {
        const search = document.querySelector('.search-column')
        const editor = document.querySelector('.editor-column')
        const preview = document.querySelector('.preview-column')
        return {
          search: search?.getBoundingClientRect().width || 0,
          editor: editor?.getBoundingClientRect().width || 0,
          preview: preview?.getBoundingClientRect().width || 0
        }
      })
      expect(workspaceWidths.editor).toBeGreaterThan(workspaceWidths.search)
      expect(workspaceWidths.editor).toBeGreaterThan(workspaceWidths.preview)

      const resultListMetrics = await page.locator('.result-list').evaluate((node) => ({
        overflowY: getComputedStyle(node).overflowY,
        clientHeight: node.clientHeight,
        scrollHeight: node.scrollHeight
      }))
      expect(['auto', 'scroll']).toContain(resultListMetrics.overflowY)
      expect(resultListMetrics.clientHeight).toBeGreaterThan(0)
      expect(resultListMetrics.scrollHeight).toBeGreaterThanOrEqual(resultListMetrics.clientHeight)

      const toolbarPosition = await page.locator('.editor-shell .toolbar-shell').evaluate((node) => getComputedStyle(node).position)
      expect(toolbarPosition).toBe('static')
      await expect(page.locator('.result-card.active')).toContainText(`第 ${originalQuestion.questionId} 题`)
      await expect(page.locator('.result-card.active')).toContainText(originalTitle)
      await expect(publishButton).toBeEnabled()

      await expect(page.locator('.preview-card')).toHaveCount(1)
      await expect(page.getByRole('heading', { name: '发布前检查' })).toHaveCount(0)
      await expect(page.getByRole('heading', { name: '草稿状态' })).toHaveCount(0)
      const searchPanel = page.getByRole('article', { name: '题目检索面板' })
      const editorShell = page.locator('.editor-shell')
      const authoringExamSelect = editorShell.locator('label:has(span:text-is("考试"))').locator('select')
      const authoringYearInput = editorShell.locator('label').filter({ hasText: '年份' }).locator('input[type="number"]')
      const authoringQuestionIdInput = editorShell.locator('label').filter({ hasText: '题号' }).locator('input[type="number"]')
      await expect(authoringExamSelect).toBeDisabled()
      await expect(authoringYearInput).toHaveAttribute('readonly', '')
      await expect(authoringQuestionIdInput).toHaveAttribute('readonly', '')

      const titleInput = page.getByPlaceholder('例如：时间复杂度 / 银行家算法 / AOE 网')
      await expect(titleInput).toHaveValue(originalTitle)
      await titleInput.fill(updatedTitle)
      const stemInput = page.getByPlaceholder('请输入题干')
      const longStem = `${await stemInput.inputValue()}\n\n${'录题工作台独立滚动检查。'.repeat(120)}`
      await stemInput.fill(longStem)
      const stemHeightBeforeFocus = (await stemInput.boundingBox())?.height || 0

      const focusStemButton = editorShell.getByRole('button', { name: '专注编辑题干' })
      await focusStemButton.click()

      const focusWorkspaceColumns = await page.locator('.workspace').evaluate(() => {
        const workspace = document.querySelector('.workspace')
        const search = document.querySelector('.search-column')
        const editor = document.querySelector('.editor-column')
        const preview = document.querySelector('.preview-column')

        return {
          gridTemplateColumns: workspace ? getComputedStyle(workspace).gridTemplateColumns.split(' ').filter(Boolean) : [],
          searchWidth: search?.getBoundingClientRect().width || 0,
          editorWidth: editor?.getBoundingClientRect().width || 0,
          previewWidth: preview?.getBoundingClientRect().width || 0
        }
      })
      await expect(searchPanel).toBeHidden()
      await expect(page.locator('.preview-column')).toBeHidden()
      expect(focusWorkspaceColumns.gridTemplateColumns.length).toBeGreaterThanOrEqual(1)
      expect(focusWorkspaceColumns.editorWidth).toBeGreaterThan(0)

      const settledFocusWorkspaceColumns = await page.locator('.workspace').evaluate(() => {
        const search = document.querySelector('.search-column')
        const preview = document.querySelector('.preview-column')

        return {
          searchWidth: search?.getBoundingClientRect().width || 0,
          previewWidth: preview?.getBoundingClientRect().width || 0
        }
      })
      expect(settledFocusWorkspaceColumns.searchWidth).toBeLessThanOrEqual(2)
      expect(settledFocusWorkspaceColumns.previewWidth).toBeLessThanOrEqual(2)
      await expect(editorShell.locator('[data-section="options"]')).toBeHidden()
      await expect(editorShell.locator('[data-section="analysis"]')).toBeHidden()
      await expect(editorShell.locator('[data-section="points"]')).toBeHidden()

      const stemHeightAfterFocus = (await stemInput.boundingBox())?.height || 0
      expect(stemHeightAfterFocus).toBeGreaterThan(stemHeightBeforeFocus + 100)
      await expect(stemInput).toHaveValue(longStem)

      await page.keyboard.press('Escape')
      await expect(searchPanel).toBeVisible()
      await expect(page.locator('.preview-card')).toBeVisible()
      await expect(editorShell.locator('[data-section="options"]')).toBeVisible()
      await expect(stemInput).toHaveValue(longStem)

      const previewResponsePromise = refreshAuthoringPreview(page)
      await previewResponsePromise
      await expect(page.locator('.preview-card')).toHaveCount(1)
      await expect(page.locator('.preview-block').first()).toContainText(updatedTitle)
      await expect(page.locator('.preview-paper-frame')).toHaveCount(1)

      const scrollMetrics = await page.locator('.workspace').evaluate(() => {
        const result = document.querySelector('.result-list')
        const editor = document.querySelector('.editor-content')
        const preview = document.querySelector('.preview-scroll')
        const root = document.scrollingElement
        return {
          page: root ? { clientHeight: root.clientHeight, scrollHeight: root.scrollHeight } : null,
          result: result ? { clientHeight: result.clientHeight, scrollHeight: result.scrollHeight, overflowY: getComputedStyle(result).overflowY } : null,
          editor: editor ? { clientHeight: editor.clientHeight, scrollHeight: editor.scrollHeight, overflowY: getComputedStyle(editor).overflowY } : null,
          preview: preview ? { clientHeight: preview.clientHeight, scrollHeight: preview.scrollHeight, overflowY: getComputedStyle(preview).overflowY } : null
        }
      })
      expect(scrollMetrics.page).toBeTruthy()
      expect(scrollMetrics.result?.scrollHeight).toBeGreaterThan(scrollMetrics.result?.clientHeight || 0)
      expect(scrollMetrics.editor?.scrollHeight).toBeGreaterThan(scrollMetrics.editor?.clientHeight || 0)
      expect(scrollMetrics.preview?.scrollHeight).toBeGreaterThan(scrollMetrics.preview?.clientHeight || 0)
      expect(['auto', 'scroll']).toContain(scrollMetrics.editor?.overflowY)
      expect(['auto', 'scroll']).toContain(scrollMetrics.preview?.overflowY)

      const initialScrollOffsets = await page.evaluate(() => {
        const result = document.querySelector('.result-list')
        const editor = document.querySelector('.editor-content')
        const preview = document.querySelector('.preview-scroll')
        return {
          result: result?.scrollTop || 0,
          editor: editor?.scrollTop || 0,
          preview: preview?.scrollTop || 0
        }
      })

      const afterLeftScroll = await page.evaluate(() => {
        const result = document.querySelector('.result-list')
        const editor = document.querySelector('.editor-content')
        const preview = document.querySelector('.preview-scroll')
        result.scrollTop = 240
        return {
          result: result.scrollTop,
          editor: editor.scrollTop,
          preview: preview.scrollTop
        }
      })
      expect(afterLeftScroll.result).toBeGreaterThan(0)
      expect(afterLeftScroll.editor).toBe(initialScrollOffsets.editor)
      expect(afterLeftScroll.preview).toBe(initialScrollOffsets.preview)

      const afterEditorScroll = await page.evaluate(() => {
        const result = document.querySelector('.result-list')
        const editor = document.querySelector('.editor-content')
        const preview = document.querySelector('.preview-scroll')
        editor.scrollTop = 320
        return {
          result: result.scrollTop,
          editor: editor.scrollTop,
          preview: preview.scrollTop
        }
      })
      expect(afterEditorScroll.result).toBe(afterLeftScroll.result)
      expect(afterEditorScroll.editor).toBeGreaterThan(0)
      expect(afterEditorScroll.preview).toBe(afterLeftScroll.preview)

      const afterPreviewScroll = await page.evaluate(() => {
        const result = document.querySelector('.result-list')
        const editor = document.querySelector('.editor-content')
        const preview = document.querySelector('.preview-scroll')
        preview.scrollTop = 280
        return {
          result: result.scrollTop,
          editor: editor.scrollTop,
          preview: preview.scrollTop
        }
      })
      expect(afterPreviewScroll.result).toBe(afterEditorScroll.result)
      expect(afterPreviewScroll.editor).toBe(afterEditorScroll.editor)
      expect(afterPreviewScroll.preview).toBeGreaterThan(0)

      const saveResponsePromise = page.waitForResponse(
        (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/save-markdown')
      )
      await page.getByRole('button', { name: '保存源文件' }).click()
      const saveResponse = await saveResponsePromise
      expect(saveResponse.ok()).toBeTruthy()
      await expect(page.getByText('源文件已保存到题库目录。')).toBeVisible()

      const publishResponsePromise = page.waitForResponse(
        (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/publish')
      )
      await publishButton.click()
      const publishResponse = await publishResponsePromise
      expect(publishResponse.ok()).toBeTruthy()
      const publishPayload = await publishResponse.json()

      await expect(page.getByText('题目已保存并发布到题库。')).toBeVisible()
      expect(publishPayload?.question?.questionUid).toBe(originalQuestion.questionUid)
      expect(publishPayload?.question?.title).toBe(updatedTitle)

      const uiAccessToken = await getAdminAccessToken(page)
      expect(uiAccessToken).toBeTruthy()

      const loadedDraft = await waitForAuthoringDraftTitle(request, uiAccessToken, originalQuestion.questionUid, updatedTitle)
      expect(loadedDraft?.question?.questionUid).toBe(originalQuestion.questionUid)
      expect(loadedDraft?.sourceSummary?.hasDatabase).toBeTruthy()

      await page.getByRole('button', { name: '新建题目' }).click()
      await expect(authoringExamSelect).toBeEnabled()
      await expect(authoringYearInput).not.toHaveAttribute('readonly', '')
      await expect(authoringQuestionIdInput).not.toHaveAttribute('readonly', '')
      await expect(publishButton).toBeDisabled()
    } catch (error) {
      testError = error
      throw error
    } finally {
      try {
        const currentDraft = await loadAuthoringQuestionApi(request, adminToken, originalQuestion.questionUid)

        if (String(currentDraft?.question?.title || '') !== originalTitle) {
          const restoredDraft = await publishAuthoringDraftApi(request, adminToken, originalPayload)
          expect(restoredDraft?.question?.questionUid).toBe(originalQuestion.questionUid)
          expect(restoredDraft?.question?.title).toBe(originalTitle)
        }
      } catch (restoreError) {
        if (!testError) {
          throw restoreError
        }
        console.error('admin authoring restore failed', restoreError)
      }
    }
  })

  test('录题发布失败时不会把草稿误显示为已发布', async ({ page, request }) => {
    test.slow()

    const runStamp = createRunStamp()
    const adminToken = await loginAdminApi(request)
    const fixture = await getAdminQuestionFixture(request, adminToken)
    const originalQuestion = fixture.detail.question
    const originalPayload = buildQuestionPayload(originalQuestion)
    const updatedTitle = `${String(originalQuestion?.title || '')} [发布失败 ${runStamp}]`
    const updatedStem = `${String(originalQuestion?.stem || '')}\n\n发布失败保留草稿 ${runStamp}`
    let testError = null

    try {
      await loginAdminUi(page)
      const questionCard = await loadAuthoringQuestionInUi(page, originalQuestion)

      const titleInput = page.getByPlaceholder('例如：时间复杂度 / 银行家算法 / AOE 网')
      const stemInput = page.getByPlaceholder('请输入题干')
      const publishButton = page.getByRole('button', { name: '发布到题库' })

      await titleInput.fill(updatedTitle)
      await stemInput.fill(updatedStem)

      const previewResponse = await refreshAuthoringPreview(page)
      expect(previewResponse.ok()).toBeTruthy()
      await expect(page.locator('.preview-block').first()).toContainText(updatedTitle)
      await expect(page.locator('.preview-block').first()).toContainText(`发布失败保留草稿 ${runStamp}`)

      const saveResponsePromise = page.waitForResponse(
        (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/save-markdown')
      )
      await page.getByRole('button', { name: '保存源文件' }).click()
      const saveResponse = await saveResponsePromise
      expect(saveResponse.ok()).toBeTruthy()

      await expect(page.getByText('源文件已保存到题库目录。')).toBeVisible()
      await expect(questionCard).toContainText('源文件已更新，待发布')
      await expect(questionCard).not.toContainText('源文件与已发布内容一致')

      await page.route('**/api/v1/admin/authoring/publish', async (route) => {
        await route.fulfill({
          status: 500,
          contentType: 'application/json',
          body: JSON.stringify({ detail: '发布到题库失败，请稍后重试' })
        })
      })

      const publishResponsePromise = page.waitForResponse(
        (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/publish')
      )
      await publishButton.click()
      const publishResponse = await publishResponsePromise

      expect(publishResponse.status()).toBe(500)
      await expect(page.locator('.dock-feedback.error')).toContainText('发布到题库失败，请稍后重试')
      await expect(page.getByText('题目已保存并发布到题库。')).toHaveCount(0)
      await expect(questionCard).toContainText('源文件已更新，待发布')
      await expect(questionCard).not.toContainText('源文件与已发布内容一致')
      await expect(titleInput).toHaveValue(updatedTitle)
      await expect(stemInput).toHaveValue(updatedStem)
      await expect(page.locator('.preview-block').first()).toContainText(updatedTitle)
      await expect(page.locator('.preview-block').first()).toContainText(`发布失败保留草稿 ${runStamp}`)
      await page.getByRole('tab', { name: '导出' }).click()
      await expect(page.locator('.preview-block.export-block')).toContainText(updatedTitle)
      await expect(page.locator('.preview-block.export-block')).toContainText(`发布失败保留草稿 ${runStamp}`)
    } catch (error) {
      testError = error
      throw error
    } finally {
      try {
        const currentDraft = await loadAuthoringQuestionApi(request, adminToken, originalQuestion.questionUid)
        if (
          String(currentDraft?.question?.title || '') !== String(originalQuestion?.title || '') ||
          String(currentDraft?.question?.stem || '') !== String(originalQuestion?.stem || '')
        ) {
          const restoredDraft = await publishAuthoringDraftApi(request, adminToken, originalPayload)
          expect(restoredDraft?.question?.questionUid).toBe(originalQuestion.questionUid)
          expect(restoredDraft?.question?.title).toBe(String(originalQuestion?.title || ''))
          expect(restoredDraft?.question?.stem).toBe(String(originalQuestion?.stem || ''))
        }
      } catch (restoreError) {
        if (!testError) {
          throw restoreError
        }
        console.error('admin publish failure restore failed', restoreError)
      }
    }
  })


  test('管理端请求返回 401 时会清空会话并退回登录页', async ({ page, request }) => {
    await loginAdminUi(page)
    const adminToken = await loginAdminApi(request)
    const fixture = await getAdminQuestionFixture(request, adminToken)
    await loadAuthoringQuestionInUi(page, fixture.detail.question)
    await expect(page.getByRole('button', { name: /^(刷新预览|生成预览)$/ })).toBeEnabled()

    let authoringExpiredOnce = false
    await page.route('**/api/v1/admin/authoring/preview', async (route) => {
      if (authoringExpiredOnce) {
        await route.continue()
        return
      }
      authoringExpiredOnce = true
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '登录已过期，请重新进入管理台' })
      })
    })

    const authoringExpiredResponse = page.waitForResponse(
      (response) => response.request().method() === 'POST' && response.url().includes('/api/v1/admin/authoring/preview')
    )
    await page.getByRole('button', { name: /^(刷新预览|生成预览)$/ }).click()
    await authoringExpiredResponse

    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()
    await expect(page).toHaveURL(/\/admin\/login$/)
    await expect(page.locator('.feedback.error')).toContainText('登录已过期，请重新进入管理台')
    await expect(page.locator('.workspace-nav')).toHaveCount(0)
    await expect
      .poll(() => page.evaluate(() => sessionStorage.getItem('admin.auth.session.v1')))
      .toBeNull()

    await loginAdminUi(page)

    let searchExpiredOnce = false
    await page.route('**/api/v1/admin/authoring/search*', async (route) => {
      if (searchExpiredOnce) {
        await route.continue()
        return
      }
      searchExpiredOnce = true
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({ detail: '登录已过期，请重新进入管理台' })
      })
    })

    const searchExpiredResponse = page.waitForResponse(
      (response) => response.request().method() === 'GET' && response.url().includes('/api/v1/admin/authoring/search?')
    )
    await page.getByRole('button', { name: '查询题目' }).click()
    await searchExpiredResponse

    await expect(page.getByRole('heading', { name: '管理员登录' })).toBeVisible()
    await expect(page).toHaveURL(/\/admin\/login$/)
    await expect(page.locator('.feedback.error')).toContainText('登录已过期，请重新进入管理台')
    await expect(page.locator('.workspace-nav')).toHaveCount(0)
    await expect
      .poll(() => page.evaluate(() => sessionStorage.getItem('admin.auth.session.v1')))
      .toBeNull()
  })
})
